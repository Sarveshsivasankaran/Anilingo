package com.anilingo.app;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.res.AssetFileDescriptor;
import android.content.res.AssetManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.Window;
import android.view.WindowInsets;
import android.webkit.CookieManager;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

import java.io.BufferedInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URL;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends Activity {
    private static final int LOCAL_PORT = 18473;
    private static final String UPSTREAM_API = "http://127.0.0.1:5173";
    private static final int MAX_BODY_BYTES = 1024 * 1024;
    private static final int MAX_HEADERS = 64;
    private static final int MAX_SERVER_THREADS = 16;

    private static final Set<String> ALLOWED_METHODS = new HashSet<>(
            Arrays.asList("GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD")
    );
    private static final Set<String> PUBLIC_FILES = new HashSet<>(
            Arrays.asList(
                    "index.html",
                    "styles.css",
                    "app.js",
                    "lessons.js",
                    "player.js",
                    "credits.html",
                    "credits.js",
                    "manifest.webmanifest"
            )
    );
    private static final Set<String> ALLOWED_ASSET_EXTS = new HashSet<>(
            Arrays.asList(".mp4", ".webp", ".png", ".svg", ".js", ".txt", ".jpg", ".jpeg", ".ico")
    );

    private WebView webView;
    private LocalAppServer localServer;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        Window window = getWindow();
        window.setStatusBarColor(Color.parseColor("#101113"));
        window.setNavigationBarColor(Color.parseColor("#101113"));

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.parseColor("#101113"));
        root.setOnApplyWindowInsetsListener((v, insets) -> {
            if (Build.VERSION.SDK_INT >= 30) {
                android.graphics.Insets sys = insets.getInsets(WindowInsets.Type.systemBars());
                v.setPadding(sys.left, sys.top, sys.right, sys.bottom);
            } else {
                v.setPadding(
                        insets.getSystemWindowInsetLeft(),
                        insets.getSystemWindowInsetTop(),
                        insets.getSystemWindowInsetRight(),
                        insets.getSystemWindowInsetBottom()
                );
            }
            return insets;
        });

        webView = new WebView(this);
        webView.setBackgroundColor(Color.parseColor("#101113"));
        root.addView(webView, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
        ));
        setContentView(root);

        configureWebView(webView);

        localServer = new LocalAppServer(getAssets(), LOCAL_PORT);
        int port = localServer.start();
        webView.loadUrl("http://127.0.0.1:" + port + "/index.html");
    }

    private void configureWebView(WebView wv) {
        CookieManager cookies = CookieManager.getInstance();
        cookies.setAcceptCookie(true);
        cookies.setAcceptThirdPartyCookies(wv, false);

        WebSettings s = wv.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setUseWideViewPort(true);
        s.setLoadWithOverviewMode(true);
        String ua = s.getUserAgentString();
        if (ua != null) {
            s.setUserAgentString(ua + " Anilingo/1.0.0");
        }

        wv.setWebChromeClient(new WebChromeClient());
        wv.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                String scheme = uri.getScheme();
                String host = uri.getHost();
                if ("http".equals(scheme) && ("127.0.0.1".equals(host) || "localhost".equals(host))) {
                    return false;
                }
                if (request.isForMainFrame()) {
                    if ("https".equals(scheme) || "http".equals(scheme)) {
                        try {
                            startActivity(new Intent(Intent.ACTION_VIEW, uri));
                        } catch (ActivityNotFoundException ignored) {
                        }
                    }
                    return true;
                }
                return false;
            }
        });
    }

    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
            return;
        }
        super.onBackPressed();
    }

    @Override
    protected void onPause() {
        super.onPause();
        CookieManager.getInstance().flush();
        if (webView != null) webView.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (webView != null) webView.onResume();
    }

    @Override
    protected void onDestroy() {
        if (localServer != null) localServer.stop();
        if (webView != null) webView.destroy();
        super.onDestroy();
    }

    /**
     * Lightweight loopback HTTP server serving bundled PWA assets with byte-range 206 support
     * and forwarding /api/* requests to the FastAPI OTP backend (e.g. via adb reverse tcp:5173).
     */
    private static final class LocalAppServer {
        private final AssetManager assets;
        private final int preferredPort;
        private final ExecutorService pool = Executors.newFixedThreadPool(MAX_SERVER_THREADS);
        private ServerSocket serverSocket;
        private int boundPort;
        private volatile boolean running;

        LocalAppServer(AssetManager assets, int preferredPort) {
            this.assets = assets;
            this.preferredPort = preferredPort;
        }

        int start() {
            try {
                try {
                    serverSocket = new ServerSocket(preferredPort, 32, InetAddress.getByName("127.0.0.1"));
                } catch (IOException busy) {
                    serverSocket = new ServerSocket(0, 32, InetAddress.getByName("127.0.0.1"));
                }
                boundPort = serverSocket.getLocalPort();
                running = true;
                Thread acceptThread = new Thread(() -> {
                    while (running) {
                        try {
                            Socket client = serverSocket.accept();
                            pool.execute(() -> handleClient(client));
                        } catch (IOException ignored) {
                            break;
                        }
                    }
                }, "anilingo-httpd");
                acceptThread.setDaemon(true);
                acceptThread.start();
                return boundPort;
            } catch (IOException e) {
                throw new RuntimeException("Failed to start local app server", e);
            }
        }

        void stop() {
            running = false;
            if (serverSocket != null) {
                try { serverSocket.close(); } catch (IOException ignored) {}
            }
            pool.shutdownNow();
        }

        private boolean isAllowedHost(String hostHeader) {
            if (hostHeader == null) return true;
            String normalized = hostHeader.trim().toLowerCase(Locale.US);
            return normalized.equals("127.0.0.1:" + boundPort)
                    || normalized.equals("localhost:" + boundPort)
                    || normalized.equals("127.0.0.1")
                    || normalized.equals("localhost");
        }

        private void handleClient(Socket socket) {
            try (Socket s = socket) {
                s.setSoTimeout(15000);
                BufferedInputStream in = new BufferedInputStream(s.getInputStream());
                OutputStream out = s.getOutputStream();

                String requestLine = readLine(in);
                if (requestLine == null || requestLine.isEmpty()) return;
                String[] parts = requestLine.split(" ");
                if (parts.length < 2) return;
                String method = parts[0].toUpperCase(Locale.US);
                if (!ALLOWED_METHODS.contains(method)) {
                    writeSimple(out, 405, "Method Not Allowed", "text/plain; charset=utf-8",
                            "Method Not Allowed".getBytes(StandardCharsets.UTF_8));
                    return;
                }
                String rawTarget = parts[1];

                String rangeHeader = null;
                String cookieHeader = null;
                String contentTypeHeader = null;
                String hostHeader = null;
                int contentLength = 0;
                int headerCount = 0;

                String line;
                while ((line = readLine(in)) != null && !line.isEmpty()) {
                    if (++headerCount > MAX_HEADERS) {
                        writeSimple(out, 431, "Request Header Fields Too Large", "text/plain; charset=utf-8",
                                "Too many headers".getBytes(StandardCharsets.UTF_8));
                        return;
                    }
                    int colon = line.indexOf(':');
                    if (colon <= 0) continue;
                    String name = line.substring(0, colon).trim().toLowerCase(Locale.US);
                    String val = line.substring(colon + 1).trim();
                    if ("range".equals(name)) rangeHeader = val;
                    else if ("cookie".equals(name)) cookieHeader = val;
                    else if ("content-type".equals(name)) contentTypeHeader = val;
                    else if ("host".equals(name)) hostHeader = val;
                    else if ("content-length".equals(name)) {
                        try {
                            contentLength = Integer.parseInt(val);
                        } catch (NumberFormatException bad) {
                            writeSimple(out, 400, "Bad Request", "text/plain; charset=utf-8",
                                    "Invalid Content-Length".getBytes(StandardCharsets.UTF_8));
                            return;
                        }
                    }
                }

                if (!isAllowedHost(hostHeader)) {
                    writeSimple(out, 403, "Forbidden", "text/plain; charset=utf-8",
                            "Forbidden".getBytes(StandardCharsets.UTF_8));
                    return;
                }

                if (contentLength < 0) {
                    writeSimple(out, 400, "Bad Request", "text/plain; charset=utf-8",
                            "Invalid Content-Length".getBytes(StandardCharsets.UTF_8));
                    return;
                }
                if (contentLength > MAX_BODY_BYTES) {
                    writeSimple(out, 413, "Payload Too Large", "text/plain; charset=utf-8",
                            "Payload Too Large".getBytes(StandardCharsets.UTF_8));
                    return;
                }

                byte[] body = new byte[0];
                if (contentLength > 0) {
                    body = new byte[contentLength];
                    int read = 0;
                    while (read < contentLength) {
                        int n = in.read(body, read, contentLength - read);
                        if (n < 0) {
                            writeSimple(out, 400, "Bad Request", "text/plain; charset=utf-8",
                                    "Incomplete request body".getBytes(StandardCharsets.UTF_8));
                            return;
                        }
                        read += n;
                    }
                }

                if (rawTarget.startsWith("/api/")) {
                    if (!isSafeApiTarget(rawTarget)) {
                        writeSimple(out, 400, "Bad Request", "text/plain; charset=utf-8",
                                "Invalid API path".getBytes(StandardCharsets.UTF_8));
                        return;
                    }
                    proxyApi(method, rawTarget, cookieHeader, contentTypeHeader, body, out);
                    return;
                }

                String path = rawTarget;
                int q = path.indexOf('?');
                if (q >= 0) path = path.substring(0, q);
                try {
                    path = URLDecoder.decode(path, StandardCharsets.UTF_8.name());
                } catch (IllegalArgumentException badEncoding) {
                    writeSimple(out, 400, "Bad Request", "text/plain; charset=utf-8",
                            "Bad Request".getBytes(StandardCharsets.UTF_8));
                    return;
                }
                while (path.startsWith("/")) path = path.substring(1);
                if (path.isEmpty()) path = "index.html";
                if (!isAllowedAssetPath(path)) {
                    writeSimple(out, 404, "Not Found", "text/plain; charset=utf-8",
                            "Not Found".getBytes(StandardCharsets.UTF_8));
                    return;
                }

                serveAsset(path, rangeHeader, out);
            } catch (Exception ignored) {
            }
        }

        private static boolean isSafeApiTarget(String target) {
            if (!target.startsWith("/api/")) return false;
            return !target.contains("..")
                    && !target.contains("\\")
                    && !target.contains("\r")
                    && !target.contains("\n")
                    && !target.contains("@")
                    && !target.contains("#")
                    && !target.contains(" ");
        }

        private static boolean isAllowedAssetPath(String path) {
            if (path.contains("\\") || path.indexOf('\0') >= 0) return false;
            String[] segments = path.split("/");
            for (String segment : segments) {
                if (segment.isEmpty() || ".".equals(segment) || "..".equals(segment) || segment.startsWith(".")) {
                    return false;
                }
            }
            if (PUBLIC_FILES.contains(path)) return true;
            if (path.startsWith("assets/")) {
                int dot = path.lastIndexOf('.');
                if (dot < 0) return false;
                String ext = path.substring(dot).toLowerCase(Locale.US);
                return ALLOWED_ASSET_EXTS.contains(ext);
            }
            return false;
        }

        private static String sanitizeHeaderValue(String value) {
            if (value == null) return "";
            return value.replace('\r', ' ').replace('\n', ' ').trim();
        }

        private void proxyApi(String method, String target, String cookie, String contentType, byte[] body, OutputStream out) throws IOException {
            HttpURLConnection conn = null;
            try {
                URL url = new URL(UPSTREAM_API + target);
                conn = (HttpURLConnection) url.openConnection();
                conn.setInstanceFollowRedirects(false);
                conn.setConnectTimeout(3000);
                conn.setReadTimeout(10000);
                conn.setRequestMethod(method);
                if (cookie != null) conn.setRequestProperty("Cookie", sanitizeHeaderValue(cookie));
                if (contentType != null) conn.setRequestProperty("Content-Type", sanitizeHeaderValue(contentType));
                if (body.length > 0) {
                    conn.setDoOutput(true);
                    try (OutputStream os = conn.getOutputStream()) {
                        os.write(body);
                    }
                }

                int status = conn.getResponseCode();
                String reason = sanitizeHeaderValue(conn.getResponseMessage());
                if (reason.isEmpty()) reason = "Status";
                InputStream respStream = status >= 400 ? conn.getErrorStream() : conn.getInputStream();
                byte[] respBytes = respStream != null ? readAllBytes(respStream) : new byte[0];
                String respType = sanitizeHeaderValue(conn.getContentType());
                if (respType.isEmpty()) respType = "application/json";

                StringBuilder hdr = new StringBuilder();
                hdr.append("HTTP/1.1 ").append(status).append(" ").append(reason).append("\r\n");
                hdr.append("Content-Type: ").append(respType).append("\r\n");
                hdr.append("Content-Length: ").append(respBytes.length).append("\r\n");
                hdr.append("X-Content-Type-Options: nosniff\r\n");
                hdr.append("Cache-Control: no-store\r\n");
                hdr.append("Connection: close\r\n");
                Map<String, List<String>> headers = conn.getHeaderFields();
                if (headers != null) {
                    List<String> setCookies = headers.get("Set-Cookie");
                    if (setCookies == null) setCookies = headers.get("set-cookie");
                    if (setCookies != null) {
                        for (String sc : setCookies) {
                            String cleanCookie = sanitizeHeaderValue(sc);
                            if (!cleanCookie.isEmpty()) {
                                hdr.append("Set-Cookie: ").append(cleanCookie).append("\r\n");
                            }
                        }
                    }
                }
                hdr.append("\r\n");
                out.write(hdr.toString().getBytes(StandardCharsets.US_ASCII));
                out.write(respBytes);
                out.flush();
            } catch (IOException offline) {
                byte[] err = "{\"detail\":\"SMS server offline. Connect USB (adb reverse tcp:5173) or continue as guest.\"}".getBytes(StandardCharsets.UTF_8);
                writeSimple(out, 503, "Service Unavailable", "application/json; charset=utf-8", err);
            } finally {
                if (conn != null) conn.disconnect();
            }
        }

        private void serveAsset(String assetPath, String rangeHeader, OutputStream out) throws IOException {
            String fullAsset = "www/" + assetPath;
            String mime = guessMime(assetPath);
            byte[] data;
            long totalLen;

            try (AssetFileDescriptor afd = assets.openFd(fullAsset)) {
                totalLen = afd.getLength();
                if (rangeHeader != null && rangeHeader.startsWith("bytes=")) {
                    serveAssetRange(afd, totalLen, rangeHeader, mime, out);
                    return;
                }
                try (InputStream is = afd.createInputStream()) {
                    streamFull(is, totalLen, mime, out);
                }
                return;
            } catch (IOException compressedOrMissing) {
                try (InputStream is = assets.open(fullAsset)) {
                    data = readAllBytes(is);
                } catch (IOException missing) {
                    writeSimple(out, 404, "Not Found", "text/plain; charset=utf-8", "Not Found".getBytes(StandardCharsets.UTF_8));
                    return;
                }
            }

            if (rangeHeader != null && rangeHeader.startsWith("bytes=")) {
                long[] bounds = parseRange(rangeHeader, data.length);
                if (bounds == null) {
                    String hdr = "HTTP/1.1 416 Range Not Satisfiable\r\nContent-Range: bytes */" + data.length +
                            "\r\nX-Content-Type-Options: nosniff\r\nConnection: close\r\n\r\n";
                    out.write(hdr.getBytes(StandardCharsets.US_ASCII));
                    return;
                }
                int first = (int) bounds[0];
                int last = (int) bounds[1];
                int chunkLen = last - first + 1;
                String hdr = "HTTP/1.1 206 Partial Content\r\nAccept-Ranges: bytes\r\nContent-Type: " + mime +
                        "\r\nContent-Range: bytes " + first + "-" + last + "/" + data.length +
                        "\r\nContent-Length: " + chunkLen +
                        "\r\nX-Content-Type-Options: nosniff\r\nReferrer-Policy: no-referrer\r\nConnection: close\r\n\r\n";
                out.write(hdr.getBytes(StandardCharsets.US_ASCII));
                out.write(data, first, chunkLen);
                out.flush();
                return;
            }
            writeSimple(out, 200, "OK", mime, data);
        }

        private void serveAssetRange(AssetFileDescriptor afd, long totalLen, String rangeHeader, String mime, OutputStream out) throws IOException {
            long[] bounds = parseRange(rangeHeader, totalLen);
            if (bounds == null) {
                String hdr = "HTTP/1.1 416 Range Not Satisfiable\r\nContent-Range: bytes */" + totalLen +
                        "\r\nX-Content-Type-Options: nosniff\r\nConnection: close\r\n\r\n";
                out.write(hdr.getBytes(StandardCharsets.US_ASCII));
                return;
            }
            long first = bounds[0];
            long last = bounds[1];
            long chunkLen = last - first + 1;
            String hdr = "HTTP/1.1 206 Partial Content\r\nAccept-Ranges: bytes\r\nContent-Type: " + mime +
                    "\r\nContent-Range: bytes " + first + "-" + last + "/" + totalLen +
                    "\r\nContent-Length: " + chunkLen +
                    "\r\nX-Content-Type-Options: nosniff\r\nReferrer-Policy: no-referrer\r\nConnection: close\r\n\r\n";
            out.write(hdr.getBytes(StandardCharsets.US_ASCII));
            try (InputStream is = afd.createInputStream()) {
                long toSkip = first;
                while (toSkip > 0) {
                    long skipped = is.skip(toSkip);
                    if (skipped <= 0) {
                        if (is.read() < 0) break;
                        toSkip--;
                    } else {
                        toSkip -= skipped;
                    }
                }
                byte[] buf = new byte[32768];
                long remaining = chunkLen;
                while (remaining > 0) {
                    int n = is.read(buf, 0, (int) Math.min(buf.length, remaining));
                    if (n < 0) break;
                    out.write(buf, 0, n);
                    remaining -= n;
                }
            }
            out.flush();
        }

        private static void streamFull(InputStream is, long totalLen, String mime, OutputStream out) throws IOException {
            String hdr = "HTTP/1.1 200 OK\r\nAccept-Ranges: bytes\r\nContent-Type: " + mime +
                    "\r\nContent-Length: " + totalLen +
                    "\r\nX-Content-Type-Options: nosniff\r\nReferrer-Policy: no-referrer\r\nConnection: close\r\n\r\n";
            out.write(hdr.getBytes(StandardCharsets.US_ASCII));
            byte[] buf = new byte[32768];
            int n;
            while ((n = is.read(buf)) >= 0) {
                out.write(buf, 0, n);
            }
            out.flush();
        }

        private static void writeSimple(OutputStream out, int code, String reason, String mime, byte[] data) throws IOException {
            String hdr = "HTTP/1.1 " + code + " " + reason + "\r\nAccept-Ranges: bytes\r\nContent-Type: " + mime +
                    "\r\nContent-Length: " + data.length +
                    "\r\nX-Content-Type-Options: nosniff\r\nReferrer-Policy: no-referrer\r\nConnection: close\r\n\r\n";
            out.write(hdr.getBytes(StandardCharsets.US_ASCII));
            out.write(data);
            out.flush();
        }

        private static long[] parseRange(String header, long totalLen) {
            if (totalLen <= 0) return null;
            String spec = header.substring(6).trim();
            int comma = spec.indexOf(',');
            if (comma >= 0) spec = spec.substring(0, comma).trim();
            int dash = spec.indexOf('-');
            if (dash < 0) return null;
            String startStr = spec.substring(0, dash).trim();
            String endStr = spec.substring(dash + 1).trim();
            long first;
            long last;
            try {
                if (startStr.isEmpty()) {
                    long suffix = Long.parseLong(endStr);
                    if (suffix <= 0) return null;
                    first = suffix >= totalLen ? 0 : totalLen - suffix;
                    last = totalLen - 1;
                } else {
                    first = Long.parseLong(startStr);
                    last = endStr.isEmpty() ? totalLen - 1 : Math.min(totalLen - 1, Long.parseLong(endStr));
                }
            } catch (NumberFormatException e) {
                return null;
            }
            if (first < 0 || last < 0 || first >= totalLen || first > last) return null;
            return new long[]{first, last};
        }

        private static String guessMime(String path) {
            String p = path.toLowerCase(Locale.US);
            if (p.endsWith(".html")) return "text/html; charset=utf-8";
            if (p.endsWith(".css")) return "text/css; charset=utf-8";
            if (p.endsWith(".js")) return "application/javascript; charset=utf-8";
            if (p.endsWith(".webmanifest")) return "application/manifest+json; charset=utf-8";
            if (p.endsWith(".json")) return "application/json; charset=utf-8";
            if (p.endsWith(".txt")) return "text/plain; charset=utf-8";
            if (p.endsWith(".mp4")) return "video/mp4";
            if (p.endsWith(".webp")) return "image/webp";
            if (p.endsWith(".png")) return "image/png";
            if (p.endsWith(".jpg") || p.endsWith(".jpeg")) return "image/jpeg";
            if (p.endsWith(".svg")) return "image/svg+xml";
            if (p.endsWith(".ico")) return "image/x-icon";
            return "application/octet-stream";
        }

        private static String readLine(BufferedInputStream in) throws IOException {
            ByteArrayOutputStream buf = new ByteArrayOutputStream();
            int c;
            while ((c = in.read()) != -1) {
                if (c == '\r') {
                    in.mark(1);
                    if (in.read() != '\n') in.reset();
                    break;
                }
                if (c == '\n') break;
                buf.write(c);
                if (buf.size() > 8192) break;
            }
            if (c == -1 && buf.size() == 0) return null;
            return buf.toString(StandardCharsets.US_ASCII.name());
        }

        private static byte[] readAllBytes(InputStream is) throws IOException {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[16384];
            int n;
            while ((n = is.read(buf)) >= 0) out.write(buf, 0, n);
            return out.toByteArray();
        }
    }
}
