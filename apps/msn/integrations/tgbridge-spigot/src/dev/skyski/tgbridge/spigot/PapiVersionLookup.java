package dev.skyski.tgbridge.spigot;

import org.bukkit.Bukkit;
import org.bukkit.OfflinePlayer;
import org.bukkit.entity.Player;
import org.bukkit.plugin.Plugin;

import java.lang.reflect.Method;

/**
 * Optional service lookup through the installed PlaceholderAPI's public API.
 * No bundled PAPI classes and no mandatory compile/runtime dependency.
 * Only called on the Bukkit main thread for a specific live Player event.
 */
final class PapiVersionLookup {
    private Plugin provider;
    private Method method;

    VersionFields read(Player player) {
        if (!Bukkit.isPrimaryThread()) return VersionFields.UNKNOWN;
        try {
            // Never bind a previous connection's Player to a later same-UUID connection.
            if (player == null || !player.isOnline() || Bukkit.getPlayer(player.getUniqueId()) != player)
                return VersionFields.UNKNOWN;
            Plugin current = Bukkit.getPluginManager().getPlugin("PlaceholderAPI");
            if (current == null || !current.isEnabled()) {
                clear();
                return VersionFields.UNKNOWN;
            }
            if (provider != current) {
                clear();
                Class<?> api = Class.forName("me.clip.placeholderapi.PlaceholderAPI", false,
                        current.getClass().getClassLoader());
                method = api.getMethod("setPlaceholders", OfflinePlayer.class, String.class);
                provider = current;
            }
            return VersionFields.parse(method.invoke(null, player, VersionFields.REQUEST));
        } catch (ReflectiveOperationException | LinkageError | RuntimeException unavailable) {
            clear();
            // Missing/incompatible expansions must not break chat or reveal implementation details.
            return VersionFields.UNKNOWN;
        }
    }

    void clear() {
        provider = null;
        method = null;
    }
}
