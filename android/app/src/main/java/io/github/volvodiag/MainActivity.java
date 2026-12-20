package io.github.volvodiag;

import android.Manifest;
import android.app.Activity;
import android.bluetooth.BluetoothAdapter;
import android.bluetooth.BluetoothDevice;
import android.content.ContentValues;
import android.content.pm.PackageManager;
import android.content.res.AssetManager;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.provider.MediaStore;
import android.view.View;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

/**
 * Pick the paired ELM327 adapter (or the no-car demo), start the toolkit's
 * dashboard server in-process and show it in a WebView.
 */
public class MainActivity extends Activity {
    private static final int HTTP_PORT = 8080;
    private static final int BRIDGE_PORT = 35000;
    private static final int REQ_BT = 1;

    private final Handler ui = new Handler(Looper.getMainLooper());
    private final List<BluetoothDevice> devices = new ArrayList<BluetoothDevice>();
    private Spinner deviceSpinner;
    private CheckBox msCanBox;
    private CheckBox fastBox;
    private Button connectButton;
    private Button demoButton;
    private TextView status;
    private TextView details;
    private ProgressBar progress;
    private LinearLayout statusCard;
    private WebView webView;
    private BtBridge bridge;
    private volatile boolean started;
    private volatile String pythonResult;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        setContentView(buildSetupScreen());
        if (needsBtPermission()) {
            requestPermissions(new String[]{Manifest.permission.BLUETOOTH_CONNECT}, REQ_BT);
        } else {
            loadPairedDevices();
        }
    }

    private static final int BG = 0xFF0E1317;
    private static final int CARD = 0xFF182028;
    private static final int LINE = 0xFF2A3540;
    private static final int TEXT = 0xFFE8EEF2;
    private static final int MUTED = 0xFF93A1AD;
    private static final int ACCENT = 0xFF3D8BFD;
    private static final int ERROR = 0xFFFF8A80;

    private int dp(int value) {
        return (int) (value * getResources().getDisplayMetrics().density + 0.5f);
    }

    private GradientDrawable shape(int fill, int stroke, int radiusDp) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(fill);
        g.setCornerRadius(dp(radiusDp));
        if (stroke != 0) {
            g.setStroke(dp(1), stroke);
        }
        return g;
    }

    private LinearLayout.LayoutParams block(int topMarginDp) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(topMarginDp);
        return lp;
    }

    private TextView text(String value, int sizeSp, int color) {
        TextView t = new TextView(this);
        t.setText(value);
        t.setTextSize(sizeSp);
        t.setTextColor(color);
        return t;
    }

    private TextView label(String value) {
        TextView t = text(value, 12, MUTED);
        t.setLetterSpacing(0.08f);
        t.setTypeface(Typeface.DEFAULT_BOLD);
        return t;
    }

    private LinearLayout card() {
        LinearLayout c = new LinearLayout(this);
        c.setOrientation(LinearLayout.VERTICAL);
        c.setBackground(shape(CARD, LINE, 16));
        c.setPadding(dp(16), dp(16), dp(16), dp(16));
        return c;
    }

    private Button button(String value, boolean primary) {
        Button b = new Button(this);
        b.setText(value);
        b.setAllCaps(false);
        b.setTextSize(16);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setTextColor(primary ? 0xFFFFFFFF : TEXT);
        b.setBackground(primary ? shape(ACCENT, 0, 14) : shape(0x00000000, LINE, 14));
        b.setStateListAnimator(null);
        b.setMinHeight(dp(54));
        return b;
    }

    private View buildSetupScreen() {
        getWindow().setStatusBarColor(BG);
        getWindow().setNavigationBarColor(BG);

        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(BG);
        scroll.setFillViewport(true);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(20), dp(36), dp(20), dp(24));
        scroll.addView(root);

        TextView title = text("Volvo Diag", 30, TEXT);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        root.addView(title);
        root.addView(text("Read-only diagnostics for P1 Volvos (S40, V50, C30, C70)", 14, MUTED),
                block(4));

        // Adapter
        LinearLayout adapterCard = card();
        adapterCard.addView(label("ADAPTER"));
        deviceSpinner = new Spinner(this);
        deviceSpinner.setBackground(shape(BG, LINE, 10));
        deviceSpinner.setPadding(dp(4), dp(6), dp(4), dp(6));
        adapterCard.addView(deviceSpinner, block(10));
        adapterCard.addView(text("Pair it in Android's Bluetooth settings, plug it into the "
                + "OBD port and turn the key to position II.", 13, MUTED), block(10));
        root.addView(adapterCard, block(24));

        // Options
        LinearLayout optionCard = card();
        optionCard.addView(label("OPTIONS"));
        msCanBox = new CheckBox(this);
        msCanBox.setText("Cabin bus (instrument cluster)");
        msCanBox.setTextColor(TEXT);
        msCanBox.setTextSize(15);
        optionCard.addView(msCanBox, block(6));
        optionCard.addView(text("Experimental. Needs an adapter with MS-CAN, such as the "
                + "vLinker MS. Leave off for the first connection.", 13, MUTED), block(2));
        fastBox = new CheckBox(this);
        fastBox.setText("Fast reads");
        fastBox.setTextColor(TEXT);
        fastBox.setTextSize(15);
        optionCard.addView(fastBox, block(12));
        optionCard.addView(text("Experimental. Several times faster if the adapter supports "
                + "it; turn it off if values stop updating.", 13, MUTED), block(2));
        root.addView(optionCard, block(12));

        connectButton = button("Connect to car", true);
        connectButton.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                startDashboard(false);
            }
        });
        root.addView(connectButton, block(24));

        demoButton = button("Try the demo (no car)", false);
        demoButton.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                startDashboard(true);
            }
        });
        root.addView(demoButton, block(10));

        // Status
        statusCard = card();
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        progress = new ProgressBar(this);
        progress.setVisibility(View.GONE);
        LinearLayout.LayoutParams plp = new LinearLayout.LayoutParams(dp(22), dp(22));
        plp.rightMargin = dp(12);
        row.addView(progress, plp);
        status = text("", 15, TEXT);
        row.addView(status);
        statusCard.addView(row);
        details = text("", 11, MUTED);
        details.setTypeface(Typeface.MONOSPACE);
        details.setTextIsSelectable(true);
        details.setVisibility(View.GONE);
        statusCard.addView(details, block(10));
        statusCard.setVisibility(View.GONE);
        root.addView(statusCard, block(20));

        String version = "";
        try {
            version = "Version " + getPackageManager()
                    .getPackageInfo(getPackageName(), 0).versionName + "  ·  ";
        } catch (PackageManager.NameNotFoundException ignored) {
        }
        root.addView(text(version + "Do not use while driving.", 12, MUTED), block(20));
        return scroll;
    }

    /** One line for the person, the raw text underneath for bug reports. */
    private void show(String message, boolean busy, boolean error, String raw) {
        statusCard.setVisibility(View.VISIBLE);
        progress.setVisibility(busy ? View.VISIBLE : View.GONE);
        status.setTextColor(error ? ERROR : TEXT);
        status.setText(message);
        if (raw == null || raw.length() == 0) {
            details.setVisibility(View.GONE);
        } else {
            details.setText(raw);
            details.setVisibility(View.VISIBLE);
        }
    }

    private void setButtons(boolean enabled) {
        connectButton.setEnabled(enabled);
        demoButton.setEnabled(enabled);
        connectButton.setAlpha(enabled ? 1f : 0.5f);
        demoButton.setAlpha(enabled ? 1f : 0.5f);
    }

    private static String friendly(String raw) {
        String r = raw.toLowerCase();
        if (r.contains("bluetooth:")) {
            return "Couldn't reach the adapter. Check it is plugged into the car, "
                    + "the ignition is on and no other app is connected to it.";
        }
        if (r.contains("no ms-can") || r.contains("stp54")) {
            return "This adapter did not accept the cabin-bus mode. Turn the option off "
                    + "and connect again.";
        }
        if (r.contains("no elm327") || r.contains("rejected at")) {
            return "The adapter answered, but not like an ELM327. Unplug it, plug it "
                    + "back in and try again.";
        }
        if (r.contains("timed out")) {
            return "The dashboard took too long to start. Close the app and open it again.";
        }
        return "Couldn't start. The details below help to find out why.";
    }

    private boolean needsBtPermission() {
        return Build.VERSION.SDK_INT >= 31
                && checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT)
                != PackageManager.PERMISSION_GRANTED;
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions,
                                           int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_BT) {
            if (needsBtPermission()) {
                show("Bluetooth permission denied. Only the demo is available.", false, true, null);
            } else {
                loadPairedDevices();
            }
        }
    }

    private void loadPairedDevices() {
        devices.clear();
        List<String> names = new ArrayList<String>();
        try {
            BluetoothAdapter adapter = BluetoothAdapter.getDefaultAdapter();
            if (adapter == null) {
                show("This device has no Bluetooth.", false, true, null);
            } else if (!adapter.isEnabled()) {
                show("Bluetooth is off. Switch it on and reopen the app.", false, true, null);
            } else {
                Set<BluetoothDevice> bonded = adapter.getBondedDevices();
                for (BluetoothDevice d : bonded) {
                    devices.add(d);
                    String name = d.getName();
                    names.add((name == null ? "(unnamed)" : name) + "  " + d.getAddress());
                }
                if (devices.isEmpty()) {
                    show("No paired Bluetooth devices. Pair the adapter first.", false, true, null);
                }
            }
        } catch (SecurityException e) {
            show("Bluetooth permission missing.", false, true, null);
        }
        deviceSpinner.setAdapter(new ArrayAdapter<String>(this,
                android.R.layout.simple_spinner_dropdown_item, names));
        // Preselect something that looks like an OBD adapter.
        for (int i = 0; i < names.size(); i++) {
            String n = names.get(i).toLowerCase();
            if (n.contains("vlinker") || n.contains("obd") || n.contains("elm")
                    || n.contains("vgate")) {
                deviceSpinner.setSelection(i);
                break;
            }
        }
    }

    private void startDashboard(final boolean fake) {
        if (started) {
            return;
        }
        final BluetoothDevice device;
        if (fake) {
            device = null;
        } else {
            int index = deviceSpinner.getSelectedItemPosition();
            if (index < 0 || index >= devices.size()) {
                show("Choose the paired adapter first.", false, true, null);
                return;
            }
            device = devices.get(index);
        }
        started = true;
        final boolean msCan = msCanBox.isChecked();
        final boolean fast = fastBox.isChecked();
        pythonResult = null;
        setButtons(false);
        show(fake ? "Starting the demo…" : "Connecting to the adapter…", true, false, null);

        Thread worker = new Thread(new Runnable() {
            @Override
            public void run() {
                String result;
                try {
                    copyAssets("definitions", new File(getFilesDir(), "definitions"));
                    if (device != null) {
                        bridge = new BtBridge(device, BRIDGE_PORT);
                        bridge.start();
                    }
                    if (!Python.isStarted()) {
                        Python.start(new AndroidPlatform(MainActivity.this));
                    }
                    PyObject out = Python.getInstance().getModule("android_main").callAttr(
                            "start", getFilesDir().getAbsolutePath(), fake,
                            HTTP_PORT, BRIDGE_PORT, msCan, fast);
                    result = out == null ? "" : out.toString();
                } catch (Throwable t) {
                    result = String.valueOf(t);
                }
                if (bridge != null && bridge.lastError().length() > 0) {
                    result = bridge.lastError() + "\n" + result;
                }
                pythonResult = result.length() == 0 ? "The dashboard stopped." : result;
            }
        }, "volvo-diag-python");
        worker.setDaemon(true);
        worker.start();
        waitForServer(System.currentTimeMillis() + 60000L);
    }

    /** Poll until the dashboard answers, the server thread gives up, or the deadline. */
    private void waitForServer(final long deadline) {
        new Thread(new Runnable() {
            @Override
            public void run() {
                while (System.currentTimeMillis() < deadline && pythonResult == null) {
                    if (portOpen()) {
                        ui.post(new Runnable() {
                            @Override
                            public void run() {
                                showDashboard();
                            }
                        });
                        return;
                    }
                    try {
                        Thread.sleep(300);
                    } catch (InterruptedException e) {
                        return;
                    }
                }
                final boolean stopped = pythonResult != null;
                final String message = stopped ? pythonResult
                        : "Timed out waiting for the dashboard to start.";
                ui.post(new Runnable() {
                    @Override
                    public void run() {
                        show(friendly(message), false, true, message);
                        if (stopped) {
                            // Nothing is left running, so the same screen can retry.
                            if (bridge != null) {
                                bridge.shutdown();
                                bridge = null;
                            }
                            started = false;
                            setButtons(true);
                        }
                    }
                });
            }
        }, "volvo-diag-wait").start();
    }

    private static boolean portOpen() {
        Socket s = new Socket();
        try {
            s.connect(new InetSocketAddress("127.0.0.1", HTTP_PORT), 300);
            return true;
        } catch (IOException e) {
            return false;
        } finally {
            try {
                s.close();
            } catch (IOException ignored) {
            }
        }
    }

    private void showDashboard() {
        webView = new WebView(this);
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        webView.setWebViewClient(new WebViewClient());
        // The page only ever comes from this app's own 127.0.0.1 server.
        webView.addJavascriptInterface(new LogSaver(), "Android");
        webView.setBackgroundColor(BG);
        setContentView(webView);
        webView.loadUrl("http://127.0.0.1:" + HTTP_PORT + "/app");
    }

    /** Lets the phone page save a recorded log where the Files app can see it. */
    private final class LogSaver {
        @JavascriptInterface
        public String saveCsv(String name, String text) {
            String safe = String.valueOf(name).replaceAll("[^A-Za-z0-9._-]", "_");
            try {
                byte[] data = String.valueOf(text).getBytes("UTF-8");
                if (Build.VERSION.SDK_INT >= 29) {
                    ContentValues values = new ContentValues();
                    values.put(MediaStore.MediaColumns.DISPLAY_NAME, safe);
                    values.put(MediaStore.MediaColumns.MIME_TYPE, "text/csv");
                    values.put(MediaStore.MediaColumns.RELATIVE_PATH,
                            Environment.DIRECTORY_DOWNLOADS + "/VolvoDiag");
                    Uri uri = getContentResolver().insert(
                            MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
                    if (uri == null) {
                        return "ERR:Android refused to create the file.";
                    }
                    OutputStream out = getContentResolver().openOutputStream(uri);
                    if (out == null) {
                        return "ERR:Android refused to open the file.";
                    }
                    try {
                        out.write(data);
                    } finally {
                        out.close();
                    }
                    return "Downloads/VolvoDiag/" + safe;
                }
                File dir = new File(getExternalFilesDir(null), "logs");
                dir.mkdirs();
                File file = new File(dir, safe);
                OutputStream out = new FileOutputStream(file);
                try {
                    out.write(data);
                } finally {
                    out.close();
                }
                return file.getAbsolutePath();
            } catch (Exception e) {
                return "ERR:" + e.getMessage();
            }
        }
    }

    private void copyAssets(String assetPath, File target) throws IOException {
        AssetManager assets = getAssets();
        String[] children = assets.list(assetPath);
        if (children == null || children.length == 0) {
            File parent = target.getParentFile();
            if (parent != null) {
                parent.mkdirs();
            }
            InputStream in = assets.open(assetPath);
            try {
                OutputStream out = new FileOutputStream(target);
                try {
                    byte[] buf = new byte[8192];
                    int n;
                    while ((n = in.read(buf)) >= 0) {
                        out.write(buf, 0, n);
                    }
                } finally {
                    out.close();
                }
            } finally {
                in.close();
            }
            return;
        }
        target.mkdirs();
        for (String child : children) {
            copyAssets(assetPath + "/" + child, new File(target, child));
        }
    }

    @Override
    protected void onDestroy() {
        super.onDestroy();
        if (isFinishing()) {
            if (bridge != null) {
                bridge.shutdown();
            }
            // The Python server cannot be restarted inside one process; leaving
            // the app ends it so the next launch starts clean.
            android.os.Process.killProcess(android.os.Process.myPid());
        }
    }
}
