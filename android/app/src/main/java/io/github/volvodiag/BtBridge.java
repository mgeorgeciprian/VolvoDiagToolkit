package io.github.volvodiag;

import android.bluetooth.BluetoothDevice;
import android.bluetooth.BluetoothSocket;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.UUID;

/**
 * Bluetooth-SPP to TCP bridge. Python on Android cannot open a classic
 * Bluetooth serial port, so the app listens on 127.0.0.1 and pipes every
 * accepted connection to the ELM327 adapter; the toolkit then opens the
 * adapter as socket://127.0.0.1:PORT.
 */
final class BtBridge extends Thread {
    private static final UUID SPP = UUID.fromString("00001101-0000-1000-8000-00805F9B34FB");

    private final BluetoothDevice device;
    private final ServerSocket server;
    private volatile boolean running = true;
    private volatile String lastError = "";

    BtBridge(BluetoothDevice device, int port) throws IOException {
        super("bt-bridge");
        setDaemon(true);
        this.device = device;
        this.server = new ServerSocket();
        this.server.setReuseAddress(true);   // a failed connect can be retried at once
        this.server.bind(new InetSocketAddress(InetAddress.getByName("127.0.0.1"), port), 1);
    }

    String lastError() {
        return lastError;
    }

    void shutdown() {
        running = false;
        try {
            server.close();
        } catch (IOException ignored) {
        }
    }

    @Override
    public void run() {
        while (running) {
            Socket tcp;
            try {
                tcp = server.accept();
            } catch (IOException e) {
                return;   // server closed
            }
            BluetoothSocket bt = null;
            try {
                bt = connect();
                lastError = "";
                pipeBoth(tcp, bt);
            } catch (IOException | SecurityException e) {
                lastError = "Bluetooth: " + e.getMessage();
            } finally {
                closeQuietly(tcp);
                if (bt != null) {
                    try {
                        bt.close();
                    } catch (IOException ignored) {
                    }
                }
            }
        }
    }

    private BluetoothSocket connect() throws IOException {
        // No cancelDiscovery() here: on Android 12+ it needs BLUETOOTH_SCAN, which
        // this app does not request (it never scans, it only uses paired devices).
        BluetoothSocket socket = device.createRfcommSocketToServiceRecord(SPP);
        try {
            socket.connect();
            return socket;
        } catch (IOException first) {
            try {
                socket.close();
            } catch (IOException ignored) {
            }
            // Many ELM327 clones only accept the insecure (unauthenticated) channel.
            BluetoothSocket insecure = device.createInsecureRfcommSocketToServiceRecord(SPP);
            insecure.connect();
            return insecure;
        }
    }

    private void pipeBoth(final Socket tcp, final BluetoothSocket bt) throws IOException {
        final InputStream tcpIn = tcp.getInputStream();
        final OutputStream tcpOut = tcp.getOutputStream();
        final InputStream btIn = bt.getInputStream();
        final OutputStream btOut = bt.getOutputStream();
        Thread up = new Thread(new Runnable() {
            @Override
            public void run() {
                pump(tcpIn, btOut);
                closeQuietly(tcp);
                try {
                    bt.close();
                } catch (IOException ignored) {
                }
            }
        }, "bt-bridge-up");
        up.setDaemon(true);
        up.start();
        pump(btIn, tcpOut);   // adapter -> toolkit, until either side closes
        closeQuietly(tcp);
        try {
            up.join(1000);
        } catch (InterruptedException ignored) {
            Thread.currentThread().interrupt();
        }
    }

    private static void pump(InputStream in, OutputStream out) {
        byte[] buf = new byte[1024];
        try {
            int n;
            while ((n = in.read(buf)) >= 0) {
                out.write(buf, 0, n);
                out.flush();
            }
        } catch (IOException ignored) {
        }
    }

    private static void closeQuietly(Socket s) {
        try {
            s.close();
        } catch (IOException ignored) {
        }
    }
}
