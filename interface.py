"""Interface locale Skello Money, sans serveur ni navigateur."""
import calendar
from decimal import Decimal, ROUND_HALF_UP
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from datetime import date, datetime, time, timedelta
from pathlib import Path
from urllib.request import urlopen
from zoneinfo import ZoneInfo
from dotenv import dotenv_values, set_key
from skello_money import calculate, number
import manual_shifts
import session_store
from app_paths import data_directory, asset_path

ROOT = data_directory()
BG, PANEL, TEXT, MUTED, GREEN = '#101a20', '#1a2831', '#eef5f3', '#9aafb8', '#9ee7c0'


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Skello Money · Mon temps, en euros')
        self.logo = tk.PhotoImage(file=str(asset_path('logo.png')))
        self.iconphoto(True, self.logo)
        self.geometry('1100x780')
        self.minsize(960, 720)
        self.configure(bg=BG)
        self.messages = queue.Queue()
        self.busy = False
        self.cached_data = manual_shifts.EMPTY
        self.manual_path = ROOT / 'manual_shifts.json'
        self.session_path = ROOT / 'session.json'
        self.session_autosave = True
        self.restoring = False
        config = dotenv_values(ROOT / '.env')
        today = datetime.now(ZoneInfo(config.get('TIMEZONE') or 'Europe/Paris')).date()
        self.zone = config.get('TIMEZONE') or 'Europe/Paris'
        self.url = tk.StringVar(value=config.get('SKELLO_URL') or '')
        self.rate = tk.StringVar(value=config.get('TAUX_HORAIRE') or '12.31')
        self.pause = tk.StringVar(value=config.get('PAUSE_MINUTES_PAR_HEURE') or '3')
        self.net_percent = tk.StringVar(value=config.get('NET_POURCENT_BRUT') or '78')
        self.start = tk.StringVar(value=today.replace(day=1).isoformat())
        self.end = tk.StringVar(value=today.replace(day=calendar.monthrange(today.year, today.month)[1]).isoformat())
        self.filter = tk.StringVar()
        self.status = tk.StringVar(value='Connecte ton calendrier ou importe un fichier .ics pour commencer.')
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('Treeview', background=PANEL, fieldbackground=PANEL, foreground=TEXT, rowheight=38, borderwidth=0, font=('Segoe UI', 11))
        style.configure('Treeview.Heading', background='#243641', foreground=MUTED, relief='flat', font=('Segoe UI', 10, 'bold'))
        style.map('Treeview', background=[('selected', '#315344')], foreground=[('selected', TEXT)])
        outer = tk.Frame(self, bg=BG)
        outer.pack(fill='both', expand=True, padx=32, pady=24)
        brand = tk.Frame(outer, bg=BG)
        brand.pack(fill='x')
        self.brand_logo = self.logo.subsample(max(1, self.logo.width() // 48))
        tk.Label(brand, image=self.brand_logo, bg=BG).pack(side='left', padx=(0, 10))
        self.label(brand, 'SKELLO / MONEY', 11, GREEN, bold=True).pack(side='left')
        self.label(outer, 'Ton temps mérite des chiffres clairs.', 25, bold=True).pack(anchor='w', pady=(8, 2))
        self.label(outer, 'Ton planning, tes pauses et ton net estimé, avec le brut en repère.', 11, MUTED).pack(anchor='w', pady=(0, 20))
        settings = tk.Frame(outer, bg=PANEL, padx=18, pady=14)
        settings.pack(fill='x')
        self.label(settings, '01   TON CALENDRIER', 10, GREEN, PANEL, True).grid(row=0, column=0, columnspan=4, sticky='w', pady=(0, 10))
        self.label(settings, 'Lien personnel Skello', 10, MUTED, PANEL).grid(row=1, column=0, sticky='w')
        self.entry(settings, self.url, show='•').grid(row=2, column=0, columnspan=3, sticky='ew', padx=(0, 12), pady=(4, 10))
        self.button(settings, 'Sauvegarder la session', self.save).grid(row=2, column=3, sticky='ew')
        fields = [('Du · AAAA-MM-JJ', self.start), ('Au · AAAA-MM-JJ', self.end), ('Taux brut · €/h', self.rate), ('Pause · min/h', self.pause)]
        for i, (label, variable) in enumerate(fields):
            settings.columnconfigure(i, weight=1, uniform='field')
            self.label(settings, label, 10, MUTED, PANEL).grid(row=3, column=i, sticky='w', padx=(0, 12))
            self.entry(settings, variable).grid(row=4, column=i, sticky='ew', padx=(0, 12), pady=(4, 10))
        self.label(settings, 'Filtre du titre (facultatif)', 10, MUTED, PANEL).grid(row=5, column=0, sticky='w')
        self.entry(settings, self.filter).grid(row=6, column=0, sticky='ew', padx=(0, 12), pady=(4, 0))
        self.label(settings, 'Net / brut · % estimé', 10, MUTED, PANEL).grid(row=5, column=1, sticky='w')
        self.entry(settings, self.net_percent).grid(row=6, column=1, sticky='ew', padx=(0, 12), pady=(4, 0))
        self.import_button = self.button(settings, 'Importer un .ics', self.import_file)
        self.import_button.grid(row=6, column=2, sticky='ew', padx=(0, 12))
        self.sync_button = self.button(settings, 'Actualiser le planning  →', lambda: self.run(), primary=True)
        self.sync_button.grid(row=6, column=3, sticky='ew')
        self.label(outer, '3 min/h = 24 min sur 8 h planifiées → 7 h 36 payées. Mets 0 si les pauses sont déjà exclues.', 10, MUTED).pack(anchor='w', pady=(10, 16))
        tk.Label(outer, textvariable=self.status, bg=BG, fg=GREEN, font=('Segoe UI', 10), anchor='w', justify='left', wraplength=960).pack(fill='x', pady=(0, 12))
        cards = tk.Frame(outer, bg=BG)
        cards.pack(fill='x')
        self.values = []
        for i, title in enumerate(['NET ESTIMÉ · AVANT IMPÔT', 'HEURES PAYÉES', 'PAUSES DÉDUITES']):
            card = tk.Frame(cards, bg=PANEL, padx=18, pady=14)
            card.grid(row=0, column=i, sticky='nsew', padx=(0, 12 if i < 2 else 0))
            cards.columnconfigure(i, weight=1, uniform='card')
            self.label(card, title, 10, MUTED, PANEL, True).pack(anchor='w')
            value = self.label(card, '—', 25, GREEN if i == 0 else TEXT, PANEL, True)
            value.pack(anchor='w', pady=(5, 0))
            self.values.append(value)
            if i == 0:
                self.gross_label = self.label(card, 'Brut : —', 11, MUTED, PANEL)
                self.gross_label.pack(anchor='w', pady=(3, 0))
                self.net_hint = self.label(card, 'Hypothèse : net = 78 % du brut', 9, MUTED, PANEL)
                self.net_hint.pack(anchor='w')
        toolbar = tk.Frame(outer, bg=BG)
        toolbar.pack(fill='x', pady=(12, 8))
        self.label(toolbar, '02   DÉTAIL PAR JOUR', 10, GREEN, bold=True).pack(side='left')
        self.button(toolbar, '+ Journées / Mes ajouts', self.manual_dialog, primary=True).pack(side='right')
        self.button(toolbar, 'Recalculer localement', lambda: self.run(local=True)).pack(side='right', padx=8)
        table_frame = tk.Frame(outer, bg=PANEL)
        table_frame.pack(fill='both', expand=True)
        self.table = ttk.Treeview(table_frame, columns=('day', 'planned', 'pause', 'paid', 'bonus', 'amount'), show='headings', height=4)
        for key, title in zip(self.table['columns'], ['Journée', 'Planning', 'Pause', 'Heures payées', 'Majoration', 'Brut estimé']):
            self.table.heading(key, text=title)
            self.table.column(key, anchor='center', width=150)
        scroll = ttk.Scrollbar(table_frame, orient='vertical', command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        self.table.pack(fill='both', expand=True)
        self.label(outer, 'Dimanche +30 % inclus, après déduction des pauses • Hors autres primes, majorations et mensualisation.', 9, MUTED).pack(anchor='w')
        self.after(100, self.poll)
        self.protocol('WM_DELETE_WINDOW', self.close_session)
        self.after(200, self.restore_session)

    def persist_session(self):
        fields = {key: getattr(self, key).get() for key in session_store.FIELDS}
        session_store.save(self.session_path, fields, self.cached_data, self.zone)

    def restore_session(self):
        try:
            saved = session_store.load(self.session_path)
            if saved is None:
                return
            for key in session_store.FIELDS:
                getattr(self, key).set(saved['fields'][key])
            self.zone = saved['zone']
            self.cached_data = saved['data']
            self.restoring = True
            self.run(local=True)
        except Exception:
            self.session_autosave = False
            self.status.set('Session illisible : fichier conservé. Sauvegarde automatique désactivée ; « Sauvegarder la session » permet de la remplacer.')

    def close_session(self):
        if self.session_autosave:
            try:
                self.persist_session()
            except Exception:
                messagebox.showerror('Sauvegarde impossible', 'La session n’a pas pu être enregistrée. La fenêtre reste ouverte pour réessayer.')
                return
        for callback in self.tk.call('after', 'info'):
            self.after_cancel(callback)
        self.destroy()

    def label(self, parent, text, size, color=TEXT, bg=BG, bold=False):
        return tk.Label(parent, text=text, bg=bg, fg=color, font=('Segoe UI', size, 'bold' if bold else 'normal'))

    def entry(self, parent, variable, **kw):
        return tk.Entry(parent, textvariable=variable, bg='#101c24', fg=TEXT, insertbackground=GREEN, relief='flat', font=('Segoe UI', 11), width=18, highlightthickness=1, highlightbackground='#344852', highlightcolor=GREEN, **kw)

    def button(self, parent, text, command, primary=False):
        return tk.Button(parent, text=text, command=command, bg=GREEN if primary else '#2b414c', fg=BG if primary else TEXT, activebackground='#bdf5d7', activeforeground=BG, relief='flat', padx=10, pady=7, cursor='hand2', font=('Segoe UI', 10, 'bold'))

    def save(self):
        try:
            if not 0 < number(self.net_percent.get()) <= 100:
                raise ValueError()
            number(self.rate.get())
            pause = number(self.pause.get())
            if pause >= 60:
                raise ValueError('La pause doit être inférieure à 60 min/h.')
            url = self.url.get().strip()
            if url and not url.startswith(('https://', 'webcal://')):
                raise ValueError('Le lien doit commencer par https:// ou webcal://.')
            for key, value in [('SKELLO_URL', url), ('TAUX_HORAIRE', self.rate.get()), ('PAUSE_MINUTES_PAR_HEURE', self.pause.get()), ('NET_POURCENT_BRUT', self.net_percent.get())]:
                set_key(ROOT / '.env', key, value)
            self.persist_session()
            self.session_autosave = True
            self.status.set('Session sauvegardée : dates, réglages et calendrier. Les ajouts manuels sont également conservés localement.')
        except Exception:
            messagebox.showerror('Paramètres', 'Vérifie le taux, la pause (0 à moins de 60), le net (plus de 0 à 100 %) et le lien HTTPS ou webcal.')

    def import_file(self):
        path = filedialog.askopenfilename(title='Importer ton planning', filetypes=[('Calendrier', '*.ics')])
        if path:
            self.run(path)

    def manual_dialog(self):
        if self.busy:
            return
        dialog = tk.Toplevel(self)
        dialog.title('Mes journées prévisionnelles')
        dialog.configure(bg=BG)
        dialog.geometry('700x500')
        dialog.transient(self)
        dialog.grab_set()
        body = tk.Frame(dialog, bg=BG, padx=22, pady=20)
        body.pack(fill='both', expand=True)
        self.label(body, 'Compléter mon estimation', 20, bold=True).pack(anchor='w')
        self.label(body, 'Ajouts locaux · pauses et dimanche +30 % appliqués automatiquement.', 10, MUTED).pack(anchor='w', pady=8)
        form = tk.Frame(body, bg=BG)
        form.pack(fill='x')
        variables = [tk.StringVar(value=self.end.get()), tk.StringVar(value='09:00'), tk.StringVar(value='17:00')]
        for i, (title, var) in enumerate(zip(['Jour · AAAA-MM-JJ', 'Début · HH:MM', 'Fin · HH:MM'], variables)):
            self.label(form, title, 10, MUTED).grid(row=0, column=i, sticky='w')
            self.entry(form, var).grid(row=1, column=i, padx=(0, 10), pady=5)
        self.label(body, 'Fin avant début = lendemain. Pour une coupure, ajoute deux créneaux.', 10, MUTED).pack(anchor='w', pady=6)
        listing = ttk.Treeview(body, columns=('date', 'start', 'end'), show='headings', height=6)
        for key, title in zip(listing['columns'], ['Jour', 'Début', 'Fin']):
            listing.heading(key, text=title)
            listing.column(key, width=170)
        listing.pack(fill='both', expand=True, pady=8)
        def refresh():
            listing.delete(*listing.get_children())
            for row in sorted(manual_shifts.load(self.manual_path), key=lambda r: (r['date'], r['start'])):
                listing.insert('', 'end', iid=row['id'], values=(row['date'], row['start'], row['end']))
        def add():
            if self.busy:
                return
            try:
                zone = ZoneInfo(self.zone)
                row = manual_shifts.create(*(v.get().strip() for v in variables), zone)
                rows = manual_shifts.load(self.manual_path) + [row]
                a, b = manual_shifts.interval(row, zone)
                manual_shifts.estimate(self.cached_data, rows, a, b, number(self.rate.get()), number(self.pause.get()), self.filter.get(), zone)
                manual_shifts.save(self.manual_path, rows)
                refresh()
                self.start.set(min(self.start.get(), row['date']))
                last = (b - timedelta(microseconds=1)).date().isoformat()
                self.end.set(max(self.end.get(), last))
                self.run(local=True)
            except Exception as exc:
                messagebox.showerror('Ajout impossible', str(exc), parent=dialog)
        def remove():
            if self.busy:
                return
            try:
                selected = set(listing.selection())
                if not selected:
                    return
                manual_shifts.save(self.manual_path, [r for r in manual_shifts.load(self.manual_path) if r['id'] not in selected])
                refresh()
                self.run(local=True)
            except Exception as exc:
                messagebox.showerror('Suppression impossible', str(exc), parent=dialog)
        buttons = tk.Frame(body, bg=BG)
        buttons.pack(fill='x')
        self.button(buttons, 'Ajouter le créneau', add, primary=True).pack(side='left')
        self.button(buttons, 'Supprimer la sélection', remove).pack(side='right')
        try:
            refresh()
        except Exception:
            messagebox.showerror('Mes ajouts', 'Fichier des ajouts illisible. Il a été conservé.', parent=dialog)
            dialog.destroy()

    def run(self, path=None, local=False):
        if self.busy:
            return
        try:
            zone = ZoneInfo(self.zone)
            start = datetime.combine(date.fromisoformat(self.start.get()), time.min, zone)
            end = datetime.combine(date.fromisoformat(self.end.get()) + timedelta(days=1), time.min, zone)
            if end <= start:
                raise ValueError()
            rate, pause = number(self.rate.get()), number(self.pause.get())
            net_percent = number(self.net_percent.get())
            if not 0 < net_percent <= 100:
                raise ValueError()
            if pause >= 60:
                raise ValueError()
            url, contains = self.url.get().strip(), self.filter.get().strip()
            if not local and not path and not url.startswith(('https://', 'webcal://')):
                self.status.set('Ajoute ton lien de calendrier Skello ou importe un fichier .ics.')
                return
        except Exception:
            messagebox.showerror('Vérifie les paramètres', 'Dates au format AAAA-MM-JJ, fin après début, taux positif, pause entre 0 et moins de 60 min/h et net entre plus de 0 et 100 %.')
            return
        self.busy = True
        self.sync_button.configure(state='disabled')
        self.import_button.configure(state='disabled')
        self.table.delete(*self.table.get_children())
        self.gross_label.configure(text='Brut : —')
        self.net_hint.configure(text=f'Hypothèse : net = {net_percent:g} % du brut')
        for value in self.values:
            value.configure(text='—')
        self.status.set('Lecture du calendrier et calcul en cours…')
        def work():
            try:
                if local:
                    data = self.cached_data
                elif path:
                    data = Path(path).read_bytes()
                else:
                    if url.startswith('webcal://'):
                        request_url = 'https://' + url[9:]
                    else:
                        request_url = url
                    with urlopen(request_url, timeout=30) as response:
                        data = response.read(10_000_001)
                if len(data) > 10_000_000:
                    raise ValueError()
                report = manual_shifts.estimate(data, manual_shifts.load(self.manual_path), start, end, rate, pause, contains, zone)
                report['_data'] = data
                report['net_percent'] = net_percent
                self.messages.put((True, report))
            except ValueError as exc:
                self.messages.put((False, str(exc)))
            except Exception:
                self.messages.put((False, 'Lecture impossible. Vérifie le lien, la connexion ou le format du fichier ICS.'))
        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        try:
            ok, result = self.messages.get_nowait()
            self.busy = False
            self.sync_button.configure(state='normal')
            self.import_button.configure(state='normal')
            if ok:
                self.cached_data = result.pop('_data', self.cached_data)
                net_percent = Decimal(str(result.get('net_percent', '78')))
                net = (Decimal(str(result['brut_total_euros'])) * net_percent / 100).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
                self.values[0].configure(text=f"{net:,.2f} €".replace(',', ' ').replace('.', ','))
                self.gross_label.configure(text=f"Brut : {result['brut_total_euros']:,.2f} €".replace(',', ' ').replace('.', ','))
                self.net_hint.configure(text=f'Hypothèse : net = {net_percent:g} % du brut')
                self.values[1].configure(text=f"{result['heures_total']:.2f} h".replace('.', ','))
                self.values[2].configure(text=f"{sum(d['pause_minutes'] for d in result['jours']):g} min")
                for row in result['jours']:
                    self.table.insert('', 'end', values=(date.fromisoformat(row['date']).strftime('%d/%m/%Y') + (' *' if row.get('manuel') else ''), f"{row['heures_planifiees']:.2f} h", f"{row['pause_minutes']:g} min", f"{row['heures_payees']:.2f} h", '+30 % dimanche' if row['majoration_pct'] else '—', f"{row['brut_euros']:.2f} €"))
                self.status.set(f"{len(result['jours'])} journées trouvées · {result['evenements_sans_horaires_ignores']} événements sans horaires ignorés." if result['jours'] else 'Aucun shift trouvé. Vérifie les dates, le filtre et la période disponible dans le calendrier.')
                first, last = result.get('premier_evenement_source'), result.get('dernier_evenement_source')
                source = f"Événements du fichier : du {date.fromisoformat(first):%d/%m/%Y} au {date.fromisoformat(last):%d/%m/%Y}. " if first and last else 'Le fichier ne contient aucun événement daté. '
                if not result['jours']:
                    self.gross_label.configure(text='Brut : —')
                    for value in self.values:
                        value.configure(text='—')
                    self.status.set(source + 'Aucune donnée exploitable pour ta sélection : cela ne signifie pas que tu n’as pas travaillé. Importe un historique .ics ou vérifie les dates et le filtre.')
                else:
                    self.status.set(source + self.status.get() + f" {result.get('manual_count', 0)} créneaux manuels inclus (*). Le flux ne garantit pas un historique complet.")
            else:
                self.status.set(result)
            if self.restoring:
                self.status.set('Session restaurée depuis la copie locale. Actualise pour récupérer les changements Skello. ' + self.status.get())
                self.restoring = False
            if ok and self.session_autosave:
                try:
                    self.persist_session()
                except Exception:
                    self.status.set(self.status.get() + ' Attention : sauvegarde de session impossible.')
        except queue.Empty:
            pass
        self.after(100, self.poll)


if __name__ == '__main__':
    App().mainloop()
