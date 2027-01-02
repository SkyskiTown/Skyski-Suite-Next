package dev.skyski.tgbridge.spigot;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Independent Java-only tests of the adapter's exact three-field display contract. */
public final class VersionFieldsTest {
    private static int passed;
    private static void check(boolean condition, String name) {
        if (!condition) throw new AssertionError(name);
        System.out.println("PASS " + name);
        passed++;
    }
    public static void main(String[] args) {
        check(VersionFields.REQUEST.equals("%hzlvps_client_version%|%hzlvps_client_protocol%|%hzlvps_server_version%"),
                "VF-01 exact allowlisted PAPI request");
        check(VersionFields.parse("1.7.6-1.7.10|5|26.4").equals(new VersionFields("1.7.6-1.7.10", "5", "26.4")),
                "VF-02 shared patch alias");
        check(VersionFields.parse("1.8.x|47|26.4").clientVersion().equals("1.8.x"), "VF-03 1.8 alias");
        check(VersionFields.parse("26.4.1|779|26.4").clientProtocol().equals("779"), "VF-04 current protocol");
        check(VersionFields.parse(null) == VersionFields.UNKNOWN, "VF-05 null provider value");
        check(VersionFields.parse(VersionFields.REQUEST) == VersionFields.UNKNOWN, "VF-06 absent expansion unchanged tokens");
        check(VersionFields.parse("unknown|unknown|unknown") == VersionFields.UNKNOWN, "VF-07 explicit unknown");
        check(VersionFields.parse("1.8.x|unknown|26.4") == VersionFields.UNKNOWN, "VF-08 partial unknown");
        check(VersionFields.parse("1.8.x|47|unknown") == VersionFields.UNKNOWN, "VF-09 unknown target");
        check(VersionFields.parse("<click:run_command>|47|26.4") == VersionFields.UNKNOWN, "VF-10 hostile markup");
        check(VersionFields.parse("1.8.x|47|26.4\nprivate") == VersionFields.UNKNOWN, "VF-11 control character");
        check(VersionFields.parse("1.8.x|47|26.4|extra") == VersionFields.UNKNOWN, "VF-12 extra field");
        check(VersionFields.parse("1.8.x|47|") == VersionFields.UNKNOWN, "VF-13 blank field");
        check(VersionFields.parse("1.8.x|-1|26.4") == VersionFields.UNKNOWN, "VF-14 negative");
        check(VersionFields.parse("1.8.x|0|26.4") == VersionFields.UNKNOWN, "VF-15 zero");
        check(VersionFields.parse("1.8.x|047|26.4") == VersionFields.UNKNOWN, "VF-16 leading zero");
        check(VersionFields.parse("1.8.x|2147483648|26.4") == VersionFields.UNKNOWN, "VF-17 overflow");
        check(VersionFields.parse("1".repeat(65)+"|47|26.4") == VersionFields.UNKNOWN, "VF-18 overlong label");
        check(VersionFields.parse("1.8.x|47|26.4 ") == VersionFields.UNKNOWN, "VF-19 trailing whitespace");
        check(VersionFields.parse(7) == VersionFields.UNKNOWN, "VF-20 non-string");
        var original = new LinkedHashMap<>(Map.of("username", "Alice", "text", "hello",
                VersionFields.CLIENT_VERSION, "not-trusted"));
        var fields = VersionFields.parse("1.9|107|26.4");
        var merged = fields.mergePlain(original);
        check(merged.get("username").equals("Alice") && merged.get("text").equals("hello"),
                "VF-21 existing core names and text preserved");
        check(merged.get(VersionFields.CLIENT_VERSION).equals("1.9") && merged.get(VersionFields.CLIENT_PROTOCOL).equals("107")
                && merged.get(VersionFields.SERVER_VERSION).equals("26.4"), "VF-22 reserved namespace exact");
        check(original.get(VersionFields.CLIENT_VERSION).equals("not-trusted"), "VF-23 original unchanged");
        check(VersionFields.removeReservedComponents(Map.of("text", "original", VersionFields.CLIENT_VERSION, "conflict"))
                .equals(Map.of("text", "original")), "VF-24 prevent component collision");
        boolean immutable = false;
        try { merged.put("new", "value"); } catch (UnsupportedOperationException expected) { immutable = true; }
        check(immutable, "VF-25 immutable event snapshot map");
        check(VersionFields.UNKNOWN.mergePlain(Map.of()).values().stream().allMatch("unknown"::equals),
                "VF-26 complete unknown triple");
        check(!fields.equals(VersionFields.parse("1.8.x|47|26.4")), "VF-27 distinct client snapshots");
        System.out.println("VERSION_FIELDS_RESULT passed=" + passed + " failed=0");
    }
}
