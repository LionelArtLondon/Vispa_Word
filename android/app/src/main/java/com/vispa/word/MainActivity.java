package com.vispa.word;

import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.appcompat.app.AppCompatActivity;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;

public class MainActivity extends AppCompatActivity {
    private WebView webView;
    private Uri currentUri;
    private boolean pageReady;
    private String pendingBase64;

    private final ActivityResultLauncher<String[]> picker =
            registerForActivityResult(new ActivityResultContracts.OpenDocument(), uri -> {
                if (uri != null) {
                    openUri(uri);
                }
            });

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        webView = new WebView(this);
        setContentView(webView);
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setDomStorageEnabled(true);
        webView.addJavascriptInterface(new Bridge(), "VispaAndroid");
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public void onPageFinished(WebView view, String url) {
                pageReady = true;
                if (pendingBase64 != null) {
                    deliver(pendingBase64);
                    pendingBase64 = null;
                } else {
                    handleIntent(getIntent());
                }
            }
        });
        webView.loadUrl("file:///android_asset/www/index.html");
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleIntent(intent);
    }

    private void handleIntent(Intent intent) {
        if (intent == null) {
            return;
        }
        Uri uri = intent.getData();
        if (uri == null && Intent.ACTION_SEND.equals(intent.getAction())) {
            uri = intent.getParcelableExtra(Intent.EXTRA_STREAM);
        }
        if (uri != null) {
            openUri(uri);
            return;
        }
        if (intent.getBooleanExtra("open_sample", false)) {
            openAsset("samples/exemple.docx");
        }
    }

    private void openUri(Uri uri) {
        currentUri = uri;
        try (InputStream input = getContentResolver().openInputStream(uri)) {
            if (input == null) {
                return;
            }
            deliverBytes(readAll(input));
        } catch (Exception error) {
            Toast.makeText(this, "Ouverture impossible", Toast.LENGTH_LONG).show();
        }
    }

    private void openAsset(String path) {
        try (InputStream input = getAssets().open(path)) {
            currentUri = null;
            deliverBytes(readAll(input));
        } catch (Exception error) {
            Toast.makeText(this, "Ouverture impossible", Toast.LENGTH_LONG).show();
        }
    }

    private void deliverBytes(byte[] data) {
        String base64 = android.util.Base64.encodeToString(data, android.util.Base64.NO_WRAP);
        if (pageReady) {
            deliver(base64);
        } else {
            pendingBase64 = base64;
        }
    }

    private void deliver(String base64) {
        webView.evaluateJavascript("window.VispaWord && window.VispaWord.openBase64('" + base64 + "')", null);
    }

    private static byte[] readAll(InputStream input) throws Exception {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        byte[] chunk = new byte[8192];
        int read;
        while ((read = input.read(chunk)) != -1) {
            buffer.write(chunk, 0, read);
        }
        return buffer.toByteArray();
    }

    public class Bridge {
        @JavascriptInterface
        public void pickDocx() {
            runOnUiThread(() -> picker.launch(new String[]{
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    "application/octet-stream"
            }));
        }

        @JavascriptInterface
        public void saveDocx(String base64) {
            runOnUiThread(() -> {
                try {
                    byte[] data = android.util.Base64.decode(base64, android.util.Base64.DEFAULT);
                    if (currentUri != null) {
                        try (OutputStream output = getContentResolver().openOutputStream(currentUri, "wt")) {
                            if (output != null) {
                                output.write(data);
                            }
                        }
                    }
                    Toast.makeText(MainActivity.this, "Document enregistré", Toast.LENGTH_SHORT).show();
                } catch (Exception error) {
                    Toast.makeText(MainActivity.this, "Enregistrement impossible", Toast.LENGTH_LONG).show();
                }
            });
        }

        @JavascriptInterface
        public String readAsset(String path) {
            try (InputStream input = getAssets().open(path)) {
                return new String(readAll(input), "UTF-8");
            } catch (Exception error) {
                return "";
            }
        }
    }
}
