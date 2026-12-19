package io.github.volvodiag;

import android.Manifest;
import android.app.Activity;
import android.bluetooth.BluetoothAdapter;
import android.bluetooth.BluetoothDevice;
import android.content.pm.PackageManager;
import android.content.res.AssetManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.view.WindowManager;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.LinearLayout;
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
    private Button connectButton;
    private Button demoButton;
    private TextView status;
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

    private View buildSetupScreen() {
        int pad = (int) (16 * getResources().getDisplayMetrics().density);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(pad, pad * 2, pad, pad);

        TextView title = new TextView(this);
        title.setText("Volvo Diag");
        title.setTextSize(24);
        root.addView(title);

        TextView hint = new TextView(this);
        hint.setText("Pair the ELM327 adapter (e.g. vLinker MS) in Android's Bluetooth "
                + "settings first, plug it into the car and switch the ignition on.\n\n"
                + "Read-only tool. Do not use while driving.");
        hint.setPadding(0, pad / 2, 0, pad);
        root.addView(hint);

        deviceSpinner = new Spinner(this);
        root.addView(deviceSpinner);

        msCanBox = new CheckBox(this);
        msCanBox.setText("Experimental: 125k cabin bus (DIM) on adapters with MS-CAN");
        root.addView(msCanBox);

        connectButton = new Button(this);
        connectButton.setText("Connect to car");
        connectButton.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                startDashboard(false);
            }
        });
        root.addView(connectButton);

        demoButton = new Button(this);
        demoButton.setText("Demo (no car, synthetic data)");
        demoButton.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                startDashboard(true);
            }
        });
        root.addView(demoButton);

        status = new TextView(this);
        status.setPadding(0, pad, 0, 0);
        status.setTextIsSelectable(true);
        root.addView(status);
        return root;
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
                status.setText("Bluetooth permission denied - only the demo is available.");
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
                status.setText("This device has no Bluetooth.");
            } else if (!adapter.isEnabled()) {
                status.setText("Bluetooth is off - switch it on and reopen the app.");
            } else {
                Set<BluetoothDevice> bonded = adapter.getBondedDevices();
                for (BluetoothDevice d : bonded) {
                    devices.add(d);
                    String name = d.getName();
                    names.add((name == null ? "(unnamed)" : name) + "  " + d.getAddress());
                }
                if (devices.isEmpty()) {
                    status.setText("No paired Bluetooth devices - pair the adapter first.");
                }
            }
        } catch (SecurityException e) {
            status.setText("Bluetooth permission missing.");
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
                status.setText("Choose the paired adapter first.");
                return;
            }
            device = devices.get(index);
        }
        started = true;
        final boolean msCan = msCanBox.isChecked();
        connectButton.setEnabled(false);
        demoButton.setEnabled(false);
        status.setText(fake ? "Starting demo..." : "Connecting to the adapter...");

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
                            HTTP_PORT, BRIDGE_PORT, msCan);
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
                final String message = pythonResult != null ? pythonResult
                        : "Timed out waiting for the dashboard to start.";
                ui.post(new Runnable() {
                    @Override
                    public void run() {
                        status.setText(message + "\n\nClose and reopen the app to retry.");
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
        setContentView(webView);
        webView.loadUrl("http://127.0.0.1:" + HTTP_PORT + "/");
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
