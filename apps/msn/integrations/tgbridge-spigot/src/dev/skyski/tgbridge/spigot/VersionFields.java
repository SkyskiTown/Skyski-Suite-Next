package dev.skyski.tgbridge.spigot;

import java.util.LinkedHashMap;
import java.util.Collections;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

/** Bounded, immutable display data. Never used as evidence of player identity. */
record VersionFields(String clientVersion, String clientProtocol, String serverVersion) {
    static final String CLIENT_VERSION = "hzlvps_client_version";
    static final String CLIENT_PROTOCOL = "hzlvps_client_protocol";
    static final String SERVER_VERSION = "hzlvps_server_version";
    static final String REQUEST = "%" + CLIENT_VERSION + "%|%" + CLIENT_PROTOCOL + "%|%" + SERVER_VERSION + "%";
    static final VersionFields UNKNOWN = new VersionFields("unknown", "unknown", "unknown");
    private static final Set<String> NAMES = Set.of(CLIENT_VERSION, CLIENT_PROTOCOL, SERVER_VERSION);
    private static final Pattern LABEL = Pattern.compile("[0-9](?:[0-9A-Za-z. -]{0,62}[0-9A-Za-z.])?");
    private static final Pattern PROTOCOL = Pattern.compile("[1-9][0-9]{0,9}");

    static VersionFields parse(Object result) {
        if (!(result instanceof String raw) || raw.length() > 140) return UNKNOWN;
        String[] fields = raw.split("\\|", -1);
        if (fields.length != 3 || !LABEL.matcher(fields[0]).matches()
                || !PROTOCOL.matcher(fields[1]).matches() || !LABEL.matcher(fields[2]).matches()) return UNKNOWN;
        try {
            Integer.parseInt(fields[1]); // Reject protocol values that overflow an int.
            return new VersionFields(fields[0], fields[1], fields[2]);
        } catch (NumberFormatException invalid) {
            return UNKNOWN;
        }
    }

    Map<String, String> mergePlain(Map<String, String> existing) {
        var merged = new LinkedHashMap<>(existing);
        merged.put(CLIENT_VERSION, clientVersion);
        merged.put(CLIENT_PROTOCOL, clientProtocol);
        merged.put(SERVER_VERSION, serverVersion);
        return Collections.unmodifiableMap(merged);
    }

    static <T> Map<String, T> removeReservedComponents(Map<String, T> existing) {
        var merged = new LinkedHashMap<>(existing);
        NAMES.forEach(merged::remove);
        return Collections.unmodifiableMap(merged);
    }
}
