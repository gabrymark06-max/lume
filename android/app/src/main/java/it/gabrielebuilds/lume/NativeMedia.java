package it.gabrielebuilds.lume;

import android.net.Uri;
import android.util.Base64;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.URL;
import java.net.URLEncoder;
import java.util.HashMap;
import java.util.Iterator;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.GZIPOutputStream;

import org.json.JSONException;
import org.json.JSONObject;

/**
 * Scarica video e locandine dal dispositivo invece che dal proxy Vercel, con gli stessi header
 * di request_url in server.py: quel traffico non pesa sulla quota del piano Hobby.
 * Se qualcosa non va restituisce null e la richiesta prosegue verso il proxy online, come prima.
 */
final class NativeMedia {
    private static final String UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0.0.0 Safari/537.36";
    private static final Pattern URI_ATTRIBUTE = Pattern.compile("URI=\"([^\"]+)\"");

    private NativeMedia() {}

    static WebResourceResponse intercept(WebResourceRequest request, String host) {
        Uri uri = request.getUrl();
        boolean image = "/api/image".equals(uri.getPath());
        if (!"GET".equals(request.getMethod()) || !"https".equals(uri.getScheme()) || !host.equals(uri.getHost())
                || !(image || "/api/media".equals(uri.getPath()))) return null;
        String target = uri.getQueryParameter("url"), referer = uri.getQueryParameter("referer");
        if (target == null) return null;
        String range = image ? null : header(request, "Range");
        HttpURLConnection connection = null;
        try {
            for (int hop = 0; hop < 7; hop++) {
                URL url = new URL(target);
                // Le pagine del player vidxgo hanno regole proprie in server.py: restano sul proxy.
                if (!publicUrl(url) || url.getHost().endsWith(".vidxgo.co")) return null;
                connection = (HttpURLConnection) url.openConnection();
                connection.setInstanceFollowRedirects(false);
                connection.setConnectTimeout(7000);
                connection.setReadTimeout(18000);
                sourceHeaders(connection, referer);
                if (range != null) connection.setRequestProperty("Range", range);
                int status = connection.getResponseCode();
                String location = connection.getHeaderField("Location");
                if (status >= 300 && status < 400 && location != null) {
                    target = new URL(url, location).toString();
                    connection.disconnect();
                    connection = null;
                    continue;
                }
                if (status != 200 && status != 206) break;
                String type = connection.getContentType() == null ? "" : connection.getContentType().toLowerCase(Locale.ROOT);
                if (image && !type.startsWith("image/")) break;
                if (!image && (type.contains("mpegurl") || url.getPath().endsWith(".m3u8"))) {
                    byte[] body = rewriteHls(read(connection.getInputStream()), url, referer);
                    connection.disconnect();
                    return new WebResourceResponse("application/vnd.apple.mpegurl", "utf-8", 200, "OK", new HashMap<>(), new ByteArrayInputStream(body));
                }
                Map<String, String> forwarded = new HashMap<>();
                for (String name : new String[]{"Content-Range", "Accept-Ranges"}) {
                    String value = connection.getHeaderField(name);
                    if (value != null) forwarded.put(name, value);
                }
                String mime = type.isEmpty() ? "application/octet-stream" : type.split(";")[0].trim();
                return new WebResourceResponse(mime, null, status, status == 206 ? "Partial Content" : "OK", forwarded, connection.getInputStream());
            }
        } catch (IOException | RuntimeException ignored) {
            // Il proxy online riprova con le sue regole.
        }
        if (connection != null) connection.disconnect();
        return null;
    }

    /**
     * Pagina che Cloudflare nega a Vercel, scaricata dal dispositivo con gli header di source_headers
     * in server.py. Risposta JSON per window.__lumePage: final, type e body (gzip+base64), oppure error.
     */
    static String fetchPage(String target, String headersJson) {
        try {
            JSONObject headers = new JSONObject(headersJson);
            for (int hop = 0; hop < 7; hop++) {
                URL url = new URL(target);
                if (!publicUrl(url)) return error("Gli indirizzi di rete privata o locale non sono sorgenti ammesse.");
                HttpURLConnection connection = (HttpURLConnection) url.openConnection();
                try {
                    connection.setInstanceFollowRedirects(false);
                    connection.setConnectTimeout(7000);
                    connection.setReadTimeout(18000);
                    for (Iterator<String> names = headers.keys(); names.hasNext(); ) {
                        String name = names.next();
                        connection.setRequestProperty(name, headers.getString(name));
                    }
                    int status = connection.getResponseCode();
                    String location = connection.getHeaderField("Location");
                    if (status >= 300 && status < 400 && location != null) {
                        target = new URL(url, location).toString();
                        continue;
                    }
                    if (status >= 400) return error("La sorgente nega l’accesso anche dal dispositivo (HTTP " + status + ").");
                    ByteArrayOutputStream packed = new ByteArrayOutputStream();
                    try (InputStream in = connection.getInputStream(); GZIPOutputStream out = new GZIPOutputStream(packed)) {
                        byte[] buffer = new byte[65536];
                        long size = 0;
                        for (int n; (n = in.read(buffer)) != -1; ) {
                            size += n;
                            if (size > 8 * 1024 * 1024) return error("Documento troppo grande: massimo 8 MB per un catalogo.");
                            out.write(buffer, 0, n);
                        }
                    }
                    String type = connection.getContentType();
                    return new JSONObject().put("final", target).put("type", type == null ? "" : type)
                            .put("body", Base64.encodeToString(packed.toByteArray(), Base64.NO_WRAP)).toString();
                } finally {
                    connection.disconnect();
                }
            }
            return error("Troppi reindirizzamenti della sorgente.");
        } catch (IOException | JSONException | RuntimeException e) {
            return error("Connessione non riuscita o scaduta dal dispositivo.");
        }
    }

    private static String error(String message) {
        try {
            return new JSONObject().put("error", message).toString();
        } catch (JSONException e) {
            return "{\"error\":\"Pagina non disponibile.\"}";
        }
    }

    private static String header(WebResourceRequest request, String name) {
        for (Map.Entry<String, String> entry : request.getRequestHeaders().entrySet())
            if (name.equalsIgnoreCase(entry.getKey())) return entry.getValue();
        return null;
    }

    private static void sourceHeaders(HttpURLConnection connection, String referer) {
        connection.setRequestProperty("User-Agent", UA);
        connection.setRequestProperty("Accept", "*/*");
        Uri ref = referer == null ? null : Uri.parse(referer);
        if (ref == null || ref.getHost() == null || !("http".equals(ref.getScheme()) || "https".equals(ref.getScheme()))) return;
        String origin = ref.getScheme() + "://" + ref.getEncodedAuthority();
        connection.setRequestProperty("Referer", referer);
        connection.setRequestProperty("Origin", origin);
        if (ref.getHost().endsWith(".vidxgo.co")) {
            connection.setRequestProperty("Referer", origin);
            connection.setRequestProperty("Sec-Fetch-Dest", "empty");
            connection.setRequestProperty("Sec-Fetch-Mode", "cors");
            connection.setRequestProperty("Sec-Fetch-Site", "cross-site");
        }
    }

    /** Come public_url in server.py: niente reti private o locali, porte 80/443 (8443 solo HTTPS). */
    private static boolean publicUrl(URL url) throws IOException {
        String scheme = url.getProtocol();
        int port = url.getPort();
        if (!("http".equals(scheme) || "https".equals(scheme)) || url.getHost().isEmpty() || url.getUserInfo() != null) return false;
        if (port != -1 && port != 80 && port != 443 && !("https".equals(scheme) && port == 8443)) return false;
        for (InetAddress address : InetAddress.getAllByName(url.getHost())) {
            byte[] b = address.getAddress();
            if (address.isAnyLocalAddress() || address.isLoopbackAddress() || address.isLinkLocalAddress()
                    || address.isSiteLocalAddress() || address.isMulticastAddress()
                    || address instanceof Inet4Address && (b[0] & 0xff) == 100 && (b[1] & 0xc0) == 64
                    || address instanceof Inet6Address && (b[0] & 0xfe) == 0xfc) return false;
        }
        return true;
    }

    private static byte[] read(InputStream in) throws IOException {
        try (InputStream input = in) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[65536];
            for (int n; (n = input.read(buffer)) != -1; ) {
                out.write(buffer, 0, n);
                if (out.size() > 2_000_000) throw new IOException("Manifest troppo grande.");
            }
            return out.toByteArray();
        }
    }

    /** Come rewrite_hls in server.py: ogni segmento torna a /api/media e quindi passa di nuovo da qui. */
    private static byte[] rewriteHls(byte[] raw, URL base, String referer) throws IOException {
        String text = new String(raw, "UTF-8");
        if (!text.isEmpty() && text.charAt(0) == 0xFEFF) text = text.substring(1);
        StringBuilder out = new StringBuilder();
        for (String line : text.split("\r\n|\r|\n")) {
            if (!line.isEmpty() && !line.startsWith("#")) line = proxied(base, line, referer);
            else if (line.contains("URI=\"")) {
                Matcher matcher = URI_ATTRIBUTE.matcher(line);
                StringBuffer replaced = new StringBuffer();
                while (matcher.find())
                    matcher.appendReplacement(replaced, Matcher.quoteReplacement("URI=\"" + proxied(base, matcher.group(1), referer) + "\""));
                matcher.appendTail(replaced);
                line = replaced.toString();
            }
            out.append(line).append('\n');
        }
        return out.toString().getBytes("UTF-8");
    }

    private static String proxied(URL base, String target, String referer) throws IOException {
        return "/api/media?url=" + URLEncoder.encode(new URL(base, target).toString(), "UTF-8")
                + "&referer=" + URLEncoder.encode(referer == null ? "" : referer, "UTF-8");
    }
}
