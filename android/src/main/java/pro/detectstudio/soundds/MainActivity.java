package pro.detectstudio.soundds;

import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/** SoundDS web dins una WebView; l'àudio el fa la web (única font).
 *  El pont exposa window.SoundDSAndroid a la web i rep ordres del
 *  servei de mitjans (Android Auto / notificació / pantalla de bloqueig). */
public class MainActivity extends Activity {
    public static final String HOME = "https://soundds.duckdns.org/";
    private WebView web;
    private String pendingCmd = null;

    public class JsBridge {
        @JavascriptInterface public void onState(String json) {
            Bridge.stateFromWeb(json);
        }
        @JavascriptInterface public String platform() { return "android-apk"; }
    }

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        web = new WebView(this);
        setContentView(web);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, true);
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, String url) {
                return false; // tot dins l'app
            }
            @Override public void onPageFinished(WebView v, String url) {
                if (pendingCmd != null) { sendCommand(pendingCmd, 0); pendingCmd = null; }
            }
        });
        web.addJavascriptInterface(new JsBridge(), "SoundDSAndroid");
        Bridge.setListener(this::sendCommand);
        startService(new Intent(this, SoundService.class));
        if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission("android.permission.POST_NOTIFICATIONS")
                        != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 7);
        }
        if (saved != null) web.restoreState(saved);
        else web.loadUrl(HOME);
        String cmd = getIntent() != null ? getIntent().getStringExtra("cmd") : null;
        if (cmd != null) pendingCmd = cmd;
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        String cmd = intent != null ? intent.getStringExtra("cmd") : null;
        if (cmd != null) sendCommand(cmd, 0);
    }

    void sendCommand(String action, long arg) {
        if (action == null) return;
        runOnUiThread(() -> {
            String js = "window.__sounddsAuto&&window.__sounddsAuto.command("
                    + org.json.JSONObject.quote(action) + "," + arg + ")";
            web.evaluateJavascript(js, null);
        });
    }

    @Override protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
    }

    /* Segon pla / pantalla bloquejada: NO es pausa la WebView; la música
     * ha de seguir sonant amb el cotxe. El servei en primer pla manté
     * el procés viu. */
    @Override protected void onPause() { super.onPause(); }

    @Override public void onBackPressed() {
        if (web.canGoBack()) web.goBack();
        else moveTaskToBack(true); // no matar la música en sortir
    }
}
