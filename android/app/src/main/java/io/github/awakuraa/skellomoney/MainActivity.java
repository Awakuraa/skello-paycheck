package io.github.awakuraa.skellomoney;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowInsets;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Héberge l'interface web locale et lui fournit l'accès réseau et fichiers. */
public class MainActivity extends Activity {
    private static final int MAX_BYTES = 10_000_000;
    private static final int PICK_FILE = 42;
    private static final String HOME = "file:///android_asset/www/index.html";

    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private WebView webView;
    private ValueCallback<Uri[]> fileCallback;
    private boolean pageReady;
    private Intent pendingIntent;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        webView = new WebView(this);
        webView.setBackgroundColor(0xFF101A20);
        setContentView(webView);
        applyInsets(webView);

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setAllowFileAccessFromFileURLs(false);
        settings.setAllowUniversalAccessFromFileURLs(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setTextZoom(100);

        webView.addJavascriptInterface(new Bridge(), "SkelloAndroid");
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if ("file".equals(uri.getScheme())) return false;
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, uri));
                } catch (Exception ignored) {
                }
                return true;
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                pageReady = true;
                if (pendingIntent != null) {
                    Intent intent = pendingIntent;
                    pendingIntent = null;
                    handleIntent(intent);
                }
            }
        });
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (fileCallback != null) fileCallback.onReceiveValue(null);
                fileCallback = callback;
                Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.setType("*/*");
                intent.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"text/calendar", "text/plain", "application/octet-stream", "application/ics"});
                try {
                    startActivityForResult(Intent.createChooser(intent, "Importer ton planning"), PICK_FILE);
                } catch (Exception e) {
                    fileCallback = null;
                    return false;
                }
                return true;
            }
        });

        // file:///android_asset reste lisible même avec setAllowFileAccess(false).
        webView.loadUrl(HOME);
        pendingIntent = getIntent();
    }

    private void applyInsets(View view) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) return;
        view.setOnApplyWindowInsetsListener((v, insets) -> {
            Insets bars = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
            v.setPadding(bars.left, bars.top, bars.right, bars.bottom);
            return WindowInsets.CONSUMED;
        });
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        if (pageReady) handleIntent(intent);
        else pendingIntent = intent;
    }

    /** Lien webcal:// touché dans un email, ou fichier .ics ouvert avec l'application. */
    private void handleIntent(Intent intent) {
        if (intent == null || !Intent.ACTION_VIEW.equals(intent.getAction()) || intent.getData() == null) return;
        Uri uri = intent.getData();
        String scheme = uri.getScheme();
        if ("webcal".equalsIgnoreCase(scheme) || "https".equalsIgnoreCase(scheme)) {
            callJs("SkelloNative.onIncomingUrl(" + JSONObject.quote(uri.toString()) + ")");
        } else if ("content".equalsIgnoreCase(scheme) || "file".equalsIgnoreCase(scheme)) {
            executor.execute(() -> {
                try (InputStream in = getContentResolver().openInputStream(uri)) {
                    String text = readLimited(in);
                    callJs("SkelloNative.onIncomingCalendar(" + JSONObject.quote(text) + ")");
                } catch (Exception e) {
                    callJs("SkelloNative.onIncomingCalendar('')");
                }
            });
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        if (requestCode == PICK_FILE && fileCallback != null) {
            Uri[] result = null;
            if (resultCode == RESULT_OK && data != null && data.getData() != null) {
                result = new Uri[]{data.getData()};
            }
            fileCallback.onReceiveValue(result);
            fileCallback = null;
            return;
        }
        super.onActivityResult(requestCode, resultCode, data);
    }

    @Override
    public void onBackPressed() {
        callJs("(function(){var d=document.querySelector('dialog[open]');if(d){d.close();return true}return false})()",
                value -> {
                    if (!"true".equals(value)) MainActivity.super.onBackPressed();
                });
    }

    @Override
    protected void onDestroy() {
        executor.shutdownNow();
        webView.destroy();
        super.onDestroy();
    }

    private void callJs(String script) {
        callJs(script, null);
    }

    private void callJs(String script, ValueCallback<String> callback) {
        runOnUiThread(() -> webView.evaluateJavascript(script, callback));
    }

    private static String readLimited(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buffer = new byte[16384];
        int total = 0;
        int n;
        while ((n = in.read(buffer)) != -1) {
            total += n;
            if (total > MAX_BYTES) throw new IOException("too large");
            out.write(buffer, 0, n);
        }
        return new String(out.toByteArray(), StandardCharsets.UTF_8);
    }

    /** Téléchargement natif du flux Skello (pas de restriction CORS, HTTPS uniquement). */
    private class Bridge {
        @JavascriptInterface
        public void fetchCalendar(String url, String id) {
            executor.execute(() -> {
                String js;
                try {
                    URL target = new URL(url);
                    if (!"https".equalsIgnoreCase(target.getProtocol())) throw new IOException("https only");
                    HttpURLConnection connection = (HttpURLConnection) target.openConnection();
                    connection.setConnectTimeout(30_000);
                    connection.setReadTimeout(30_000);
                    connection.setInstanceFollowRedirects(true);
                    connection.setRequestProperty("Accept", "text/calendar, */*");
                    try {
                        if (connection.getResponseCode() / 100 != 2) throw new IOException("HTTP " + connection.getResponseCode());
                        try (InputStream in = connection.getInputStream()) {
                            js = "SkelloNative.onFetch(" + JSONObject.quote(id) + ",true," + JSONObject.quote(readLimited(in)) + ")";
                        }
                    } finally {
                        connection.disconnect();
                    }
                } catch (Exception e) {
                    js = "SkelloNative.onFetch(" + JSONObject.quote(id) + ",false,'network')";
                }
                callJs(js);
            });
        }
    }
}
