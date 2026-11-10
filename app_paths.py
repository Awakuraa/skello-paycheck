"""Données persistantes séparées de l'exécutable distribué."""
import os
import sys
from pathlib import Path


def data_directory():
    root = Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData' / 'Local')) / 'SkelloMoney'
    root.mkdir(parents=True, exist_ok=True)
    return root


def asset_path(name):
    return Path(__file__).resolve().parent / 'assets' / name
