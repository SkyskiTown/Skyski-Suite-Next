package dev.skyski.tgbridge.spigot;

import dev.vanutp.tgbridge.common.ILogger;
import dev.vanutp.tgbridge.common.IPlatform;
import dev.vanutp.tgbridge.common.IResourceContainer;
import dev.vanutp.tgbridge.common.TelegramBridge;
import dev.vanutp.tgbridge.common.Placeholders;
import dev.vanutp.tgbridge.common.TgbridgeEvents;
import dev.vanutp.tgbridge.common.models.*;
import kotlin.Unit;
import kotlin.UninitializedPropertyAccessException;
import kotlinx.coroutines.CoroutineScopeKt;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.serializer.gson.GsonComponentSerializer;
import net.kyori.adventure.text.serializer.legacy.LegacyComponentSerializer;
import net.md_5.bungee.chat.ComponentSerializer;
import net.minecraft.locale.Language;
import org.bukkit.Bukkit;
import org.bukkit.ChatColor;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Player;
import org.bukkit.event.*;
import org.bukkit.event.entity.PlayerDeathEvent;
import org.bukkit.event.player.*;
import org.bukkit.event.server.ServerLoadEvent;
import org.bukkit.plugin.java.JavaPlugin;

import java.nio.file.Path;
import java.util.*;
import java.util.logging.Level;
import java.util.function.Consumer;

/** Spigot 26.4 adapter for the unmodified TGBridge 0.9.14 common core. */
public final class SpigotBootstrap extends JavaPlugin implements Listener {
    private volatile boolean closing;
    private volatile List<ITgbridgePlayer> online = List.of();
    private Bridge bridge;
    private final PapiVersionLookup versionLookup = new PapiVersionLookup();
    private final Consumer<TgbridgePlayerPlaceholdersEvent> versionListener = this::addVersionPlaceholders;
    private boolean versionListenerRegistered;

    @Override public void onEnable() {
        closing = false;
        try {
            bridge = new Bridge();
            refreshPlayers();
            if (!versionListenerRegistered) {
                TgbridgeEvents.INSTANCE.getPLAYER_PLACEHOLDERS().addListener(
                        dev.vanutp.tgbridge.common.EventPriority.LOWEST, versionListener);
                versionListenerRegistered = true;
            }
            bridge.init(false);
            getServer().getPluginManager().registerEvents(this, this);
            getServer().getScheduler().runTaskTimer(this, this::refreshPlayers, 1L, 5L);
            Objects.requireNonNull(getCommand("tgbridge")).setExecutor((sender, command, label, args) -> {
                var context = new TBCommandContext(sender instanceof Player player ? snapshot(player) : null,
                        reply -> { main(() -> sender.sendMessage(reply)); return Unit.INSTANCE; });
                if (args.length == 1 && args[0].equals("reload") && sender.isOp()) {
                    return bridge.onReloadCommand(context);
                }
                if (args.length == 1 && args[0].equals("toggle")) {
                    return bridge.onToggleMuteCommand(context);
                }
                if (args.length >= 4 && args[0].equals("send") && sender.isOp()) {
                    return bridge.onSendCommand(context, args[1], args[2],
                            String.join(" ", Arrays.copyOfRange(args, 3, args.length)));
                }
                return false;
            });
            getLogger().info("Spigot 26.4 platform adapter registered (TGBridge 0.9.14 common core)");
        } catch (Exception | LinkageError error) {
            getLogger().log(Level.SEVERE, "TGBridge Spigot adapter initialization failed", error);
            getServer().getPluginManager().disablePlugin(this);
        }
    }

    @Override public void onDisable() {
        closing = true;
        online = List.of();
        versionLookup.clear();
        if (bridge != null) {
            try {
                // Upstream shutdown assumes the bot was initialized. With the
                // default placeholder configuration it was never constructed.
                bridge.getBot();
                bridge.shutdown();
            } catch (UninitializedPropertyAccessException notConfigured) {
                CoroutineScopeKt.cancel(bridge.getCoroutineScope$tgbridge_common(), null);
            } catch (Exception | LinkageError error) {
                getLogger().log(Level.WARNING, "TGBridge core shutdown failed", error);
                CoroutineScopeKt.cancel(bridge.getCoroutineScope$tgbridge_common(), null);
            }
        }
    }

    private void main(Runnable task) {
        if (closing || !isEnabled()) return;
        if (Bukkit.isPrimaryThread()) {
            task.run();
        } else {
            try {
                getServer().getScheduler().runTask(this, () -> {
                    if (!closing && isEnabled()) task.run();
                });
            } catch (org.bukkit.plugin.IllegalPluginAccessException ignored) {
                // Disable can race with a Telegram response; do not run it off-thread.
            }
        }
    }

    private PlayerSnapshot snapshot(Player player) {
        return snapshot(player, false);
    }

    private PlayerSnapshot snapshot(Player player, boolean includeVersion) {
        if (!Bukkit.isPrimaryThread()) throw new IllegalStateException("Player snapshot must be captured on server thread");
        return new PlayerSnapshot(player.getUniqueId(), player.getName(),
                ChatColor.stripColor(player.getDisplayName()),
                player.getMetadata("vanished").stream().anyMatch(value -> value.asBoolean()),
                includeVersion ? versionLookup.read(player) : VersionFields.UNKNOWN);
    }

    private void refreshPlayers() {
        var list = new ArrayList<ITgbridgePlayer>();
        for (Player player : getServer().getOnlinePlayers()) list.add(snapshot(player));
        online = List.copyOf(list);
    }

    private void addVersionPlaceholders(TgbridgePlayerPlaceholdersEvent event) {
        if (closing) return;
        // This hook is executed by upstream coroutines. Use only immutable event-captured data.
        VersionFields version = event.getPlayer() instanceof PlayerSnapshot player
                ? player.version() : VersionFields.UNKNOWN;
        Placeholders original = event.getPlaceholders();
        event.setPlaceholders(new Placeholders(version.mergePlain(original.getPlain()),
                VersionFields.removeReservedComponents(original.getComponent())));
    }

    record PlayerSnapshot(UUID uuid, String username, String displayName, boolean vanished,
                          VersionFields version) implements ITgbridgePlayer {
        @Override public UUID getUuid() { return uuid; }
        @Override public String getUsername() { return username; }
        @Override public String getDisplayName() { return displayName; }
        @Override public Object getNativePlayer() { return null; }
        @Override public String getName() { return ITgbridgePlayer.DefaultImpls.getName(this); }
        @Override public boolean isVanished() { return vanished; }
    }

    @EventHandler public void onServerLoad(ServerLoadEvent event) {
        bridge.onServerStarted();
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onChat(AsyncPlayerChatEvent event) {
        String text = event.getMessage();
        Player player = event.getPlayer();
        // The upstream bridge consumes an immutable view, not async Bukkit player state.
        main(() -> {
            if (bridge.getChatModule() == null) bridge.onChatMessage(
                    new TgbridgeMcChatMessageEvent(snapshot(player, true), Component.text(text), null, null, false));
        });
    }

    @EventHandler(priority = EventPriority.MONITOR)
    public void onJoin(PlayerJoinEvent event) {
        refreshPlayers();
        bridge.onPlayerJoin(new TgbridgeJoinEvent(snapshot(event.getPlayer(), true),
                event.getPlayer().hasPlayedBefore(), null, false, false));
    }

    @EventHandler(priority = EventPriority.MONITOR)
    public void onQuit(PlayerQuitEvent event) {
        var player = snapshot(event.getPlayer(), true);
        online = online.stream().filter(p -> !p.getUuid().equals(player.uuid())).toList();
        bridge.onPlayerLeave(new TgbridgeLeaveEvent(player, null, false, false));
    }

    @EventHandler(priority = EventPriority.MONITOR)
    public void onDeath(PlayerDeathEvent event) {
        String message = event.getDeathMessage();
        if (message != null && !message.isEmpty()) bridge.onPlayerDeath(new TgbridgeDeathEvent(
                snapshot(event.getEntity(), true), LegacyComponentSerializer.legacySection().deserialize(message), null, false));
    }

    @EventHandler(priority = EventPriority.MONITOR)
    public void onAdvancement(PlayerAdvancementDoneEvent event) {
        var display = event.getAdvancement().getDisplay();
        if (display == null || !display.shouldAnnounceChat()) return;
        bridge.onPlayerAdvancement(new TgbridgeAdvancementEvent(snapshot(event.getPlayer(), true),
                display.getType().name().toLowerCase(Locale.ROOT),
                LegacyComponentSerializer.legacySection().deserialize(display.getTitle()),
                LegacyComponentSerializer.legacySection().deserialize(display.getDescription()), null, false));
    }

    private final class Bridge extends TelegramBridge {
        private final ILogger log = new ILogger() {
            @Override public void info(Object x) { getLogger().info(String.valueOf(x)); }
            @Override public void warn(Object x) { getLogger().warning(String.valueOf(x)); }
            @Override public void error(Object x) { getLogger().severe(String.valueOf(x)); }
            @Override public void error(Object x, Throwable t) { getLogger().log(Level.SEVERE, String.valueOf(x), t); }
            private java.util.logging.Logger getLogger() { return SpigotBootstrap.this.getLogger(); }
        };
        private final IPlatform platform = new Platform();
        @Override public ILogger getLogger() { return log; }
        @Override public IPlatform getPlatform() { return platform; }
    }

    private final class Platform implements IPlatform {
        @Override public String getName() { return "spigot"; }
        @Override public Path getGameDir() { return getServer().getWorldContainer().toPath().toAbsolutePath(); }
        @Override public Path getConfigDir() { return getDataFolder().toPath().toAbsolutePath(); }
        @Override public String getMinecraftVersion() { return getServer().getBukkitVersion().split("-", 2)[0]; }
        @Override public List<ITgbridgePlayer> getOnlinePlayers() { return online; }
        @Override public boolean isModLoaded(String id) { return getServer().getPluginManager().isPluginEnabled(id); }
        @Override public boolean isModLoadedMulti(String fabric, String forge, String paper) {
            // Paper-specific optional integrations are not enabled on Spigot.
            return false;
        }
        @Override public List<IResourceContainer> getModResources() { return List.of(); }
        @Override public String getLanguageKey(String key) {
            var language = Language.getInstance();
            return language.has(key) ? language.getOrDefault(key) : null;
        }
        @Override public ITgbridgePlayer playerToTgbridge(Object nativePlayer) {
            if (!(nativePlayer instanceof Player player)) return null;
            if (Bukkit.isPrimaryThread()) return snapshot(player);
            return online.stream().filter(p -> p.getUuid().equals(player.getUniqueId())).findFirst().orElse(null);
        }
        @Override public void broadcastMessage(List<? extends ITgbridgePlayer> recipients, Component text) {
            List<UUID> ids = recipients.stream().map(ITgbridgePlayer::getUuid).distinct().toList();
            main(() -> {
                // Translate the original Adventure tree to Spigot's native Bungee component API.
                var components = ComponentSerializer.parse(GsonComponentSerializer.gson().serialize(text));
                getServer().getConsoleSender().spigot().sendMessage(components);
                for (UUID id : ids) {
                    Player player = getServer().getPlayer(id);
                    if (player != null && player.isOnline()) player.spigot().sendMessage(components);
                }
            });
        }
    }
}
