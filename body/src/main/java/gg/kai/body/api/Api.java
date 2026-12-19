package gg.kai.body.api;

import adris.altoclef.AltoClef;
import adris.altoclef.TaskCatalogue;
import adris.altoclef.butler.Butler;
import adris.altoclef.commands.BuildCommand;
import gg.kai.body.ChestGuard;
import java.util.Optional;
import net.minecraft.util.math.BlockPos;
import adris.altoclef.eventbus.EventBus;
import adris.altoclef.eventbus.events.ChatMessageEvent;
import adris.altoclef.tasks.resources.CollectFoodTask;
import adris.altoclef.ui.MessagePriority;
import adris.altoclef.util.helpers.StorageHelper;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import gg.kai.body.building.PlanCheck;
import gg.kai.body.decide.Blueprint;
import gg.kai.body.decide.Gear;
import gg.kai.body.decide.Provisions;
import gg.kai.body.decide.Wood;
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.function.Supplier;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.network.ClientPlayerEntity;
import net.minecraft.entity.EquipmentSlot;
import net.minecraft.item.ItemStack;
import net.minecraft.registry.Registries;
import net.minecraft.util.math.Vec3d;

/**
 * Schnittstelle fuers Gehirn, nur auf 127.0.0.1. Eingeschaltet mit BODY_API_PORT und BODY_API_TOKEN.
 * GET /zustand, /gegenstaende, /ereignisse?seit=N. POST /auftrag {id, befehl}, /stopp, /chat {text, an}.
 * Alles, was das Spiel beruehrt, laeuft im Spiel-Thread.
 */
public final class Api {
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final int MAX_BODY = 10_000;
    private static boolean on;

    private final AltoClef mod;
    private final byte[] token;
    private final String run = Long.toString(System.currentTimeMillis(), 36);
    private final Order order = new Order();
    private final Events events = new Events(200);

    private record Answer(int code, Object body) {
    }

    private Api(AltoClef mod, String token) {
        this.mod = mod;
        this.token = token.getBytes(StandardCharsets.UTF_8);
    }

    /** Solange das Gehirn zuhoert, schweigt der Butler. Sonst antworten zwei auf dieselbe Nachricht. */
    public static boolean isOn() {
        return on;
    }

    public static void start(AltoClef mod) {
        String port = System.getenv("BODY_API_PORT");
        String token = System.getenv("BODY_API_TOKEN");
        if (port == null || port.isBlank()) return;
        if (token == null || token.length() < 16) {
            System.out.println("[api] aus: BODY_API_TOKEN fehlt oder ist kuerzer als 16 Zeichen");
            return;
        }
        Api api = new Api(mod, token);
        EventBus.subscribe(ChatMessageEvent.class, api::heard);
        // Der Server-Thread erbt "daemon" von dem, der ihn startet. Sonst haelt er Minecraft beim Beenden offen.
        Thread starter = new Thread(() -> api.listen(Integer.parseInt(port.trim())), "body-api");
        starter.setDaemon(true);
        starter.start();
        on = true;
    }

    private void listen(int port) {
        try {
            HttpServer server = HttpServer.create(new InetSocketAddress(InetAddress.getLoopbackAddress(), port), 0);
            server.setExecutor(Executors.newFixedThreadPool(4, work -> {
                Thread thread = new Thread(work, "body-api-worker");
                thread.setDaemon(true);
                return thread;
            }));
            server.createContext("/", this::handle);
            server.start();
            System.out.println("[api] bereit auf Port " + port);
        } catch (IOException e) {
            System.out.println("[api] startet nicht: " + e);
        }
    }

    private void heard(ChatMessageEvent event) {
        String self = MinecraftClient.getInstance().getSession().getUsername();
        if (event.senderName() == null || event.senderName().equals(self)) return;
        events.add(event.senderName(), event.messageContent(), Butler.isWhisper(event.messageType()));
    }

    private void handle(HttpExchange http) throws IOException {
        Answer answer;
        try {
            answer = route(http);
        } catch (IllegalArgumentException | IOException e) {
            answer = error(400, "Anfrage nicht lesbar");
        } catch (TimeoutException e) {
            answer = error(503, "Das Spiel antwortet nicht");
        } catch (Exception e) {
            e.printStackTrace();
            answer = error(500, String.valueOf(e));
        }
        byte[] body = JSON.writeValueAsBytes(answer.body());
        http.getResponseHeaders().set("Content-Type", "application/json; charset=utf-8");
        http.sendResponseHeaders(answer.code(), body.length);
        try (var out = http.getResponseBody()) {
            out.write(body);
        }
    }

    private Answer route(HttpExchange http) throws Exception {
        String given = http.getRequestHeaders().getFirst("X-Blockmate-Token");
        if (given == null || !MessageDigest.isEqual(given.getBytes(StandardCharsets.UTF_8), token)) {
            return error(401, "Token fehlt oder ist falsch");
        }
        String request = http.getRequestMethod() + " " + http.getRequestURI().getPath();
        return switch (request) {
            case "GET /zustand" -> ok(inGameThread(this::state));
            case "GET /gegenstaende" -> ok(inGameThread(Api::catalogue));
            case "GET /ereignisse" -> news(http.getRequestURI().getQuery());
            case "GET /plan" -> plan(http.getRequestURI().getQuery());
            case "GET /plaene" -> plans();
            case "GET /truhe" -> chest(http.getRequestURI().getQuery());
            case "POST /truhe" -> release(read(http));
            case "POST /auftrag" -> command(read(http));
            case "POST /stopp" -> stop();
            case "POST /chat" -> say(read(http));
            default -> error(404, "Gibt es nicht: " + request);
        };
    }

    private Answer news(String query) {
        long since = query != null && query.matches("seit=\\d{1,18}") ? Long.parseLong(query.substring(5)) : 0;
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("start", run); // nach einem Neustart des Spiels beginnt die Zaehlung wieder bei 0
        body.put("naechstes", events.next());
        body.put("ereignisse", events.since(since));
        return ok(body);
    }

    /** All built-in and imported plans as a compact list for the brain. */
    private Answer plans() {
        List<Map<String, Object>> list = new ArrayList<>();
        for (Blueprint.Named named : Blueprint.catalog()) {
            Blueprint plan = named.plan();
            try {
                if (!PlanCheck.problems(plan).isEmpty()) continue;
            } catch (RuntimeException ignored) {
                // registry may not be ready on a very early request; the plan endpoint checks again
            }
            Map<String, Object> entry = new LinkedHashMap<>();
            entry.put("name", named.name());
            entry.put("titel", plan.title());
            entry.put("breite", plan.width());
            entry.put("hoehe", plan.height());
            entry.put("laenge", plan.length());
            entry.put("material", plan.materials());
            JsonNode meta = plan.meta();
            if (meta != null && meta.isObject()) {
                if (meta.hasNonNull("kind")) entry.put("art", meta.get("kind").asText());
                if (meta.has("tags")) {
                    List<String> tags = new ArrayList<>();
                    if (meta.get("tags").isArray()) meta.get("tags").forEach(tag -> tags.add(tag.asText()));
                    entry.put("tags", tags);
                }
                if (meta.hasNonNull("source_url")) entry.put("quelle", meta.get("source_url").asText());
            }
            list.add(entry);
        }
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("plaene", list);
        return ok(body);
    }

    /** B12: Bauplan zeigen, bevor gebaut wird. Das Holz waehlt er jetzt, damit gebaut wird, was gezeigt wurde. */
    private Answer plan(String query) throws Exception {
        Map<String, String> args = new HashMap<>();
        for (String part : (query == null ? "" : query).split("&")) {
            int equals = part.indexOf('=');
            if (equals > 0) args.put(part.substring(0, equals), part.substring(equals + 1));
        }
        String wood = args.getOrDefault("holz", "");
        if (!wood.isEmpty() && !Wood.KINDS.contains(wood)) return error(400, "Holz " + wood + " gibt es nicht");
        Blueprint plan;
        try {
            plan = Blueprint.load(args.getOrDefault("name", ""));
        } catch (IllegalArgumentException e) {
            return error(400, e.getMessage());
        }
        Blueprint raw = plan;
        return inGameThread(() -> {
            if (!AltoClef.inGame()) return error(409, "Nicht im Spiel");
            List<String> problems = PlanCheck.problems(raw);
            if (!problems.isEmpty()) return error(400, "Plan " + raw.title() + ": " + problems.get(0));
            String chosen = wood.isEmpty() ? Wood.choose(BuildCommand.inventory(mod), BuildCommand.nearbyLogs(mod)) : wood;
            Blueprint built = raw.withWood(chosen);
            List<List<Object>> blocks = new ArrayList<>();
            for (int y = 0; y < built.height(); y++) {
                for (int z = 0; z < built.length(); z++) {
                    for (int x = 0; x < built.width(); x++) {
                        String block = built.at(x, y, z);
                        if (block != null) blocks.add(List.of(x, y, z, block));
                    }
                }
            }
            Map<String, Object> body = new LinkedHashMap<>();
            body.put("titel", built.title());
            body.put("holz", chosen);
            body.put("breite", built.width());
            body.put("hoehe", built.height());
            body.put("laenge", built.length());
            body.put("material", built.materials());
            if (raw.meta() != null && raw.meta().isObject()) {
                JsonNode meta = raw.meta();
                if (meta.hasNonNull("kind")) body.put("art", meta.get("kind").asText());
                if (meta.has("tags")) body.put("tags", meta.get("tags"));
                if (meta.hasNonNull("source_url")) body.put("quelle", meta.get("source_url").asText());
                if (meta.has("converted")) body.put("konvertiert", meta.get("converted"));
            }
            body.put("bloecke", blocks); // ohne die Felder, die egal sind
            return ok(body);
        });
    }

    /** B20: Welche Truhe steht dort, und darf er sie oeffnen? */
    private Answer chest(String query) throws Exception {
        Map<String, String> args = new HashMap<>();
        for (String part : (query == null ? "" : query).split("&")) {
            int equals = part.indexOf('=');
            if (equals > 0) args.put(part.substring(0, equals), part.substring(equals + 1));
        }
        BlockPos around;
        try {
            around = new BlockPos(Integer.parseInt(args.get("x")), Integer.parseInt(args.get("y")),
                    Integer.parseInt(args.get("z")));
        } catch (NumberFormatException e) {
            return error(400, "x, y und z fehlen");
        }
        return inGameThread(() -> {
            if (!AltoClef.inGame()) return error(409, "Nicht im Spiel");
            Optional<BlockPos> found = ChestGuard.nearest(mod, around);
            if (found.isEmpty()) return error(404, "Keine Truhe in der Nähe");
            BlockPos pos = found.get();
            Map<String, Object> body = new LinkedHashMap<>();
            body.put("pos", List.of(pos.getX(), pos.getY(), pos.getZ()));
            body.put("frei", ChestGuard.mayOpen(mod, pos, false));
            return ok(body);
        });
    }

    /** B20: Ein Chef gibt eine Truhe frei oder sperrt sie wieder. */
    private Answer release(JsonNode body) throws Exception {
        if (!body.path("x").isInt() || !body.path("y").isInt() || !body.path("z").isInt() || !body.path("frei").isBoolean()) {
            return error(400, "x, y, z und frei fehlen");
        }
        BlockPos pos = new BlockPos(body.path("x").asInt(), body.path("y").asInt(), body.path("z").asInt());
        boolean released = body.path("frei").asBoolean();
        return inGameThread(() -> {
            if (!AltoClef.inGame()) return error(409, "Nicht im Spiel");
            if (!ChestGuard.isChest(mod.getWorld(), pos)) return error(404, "Dort steht keine Truhe");
            ChestGuard.release(mod, pos, released);
            return ok(Map.of("frei", ChestGuard.mayOpen(mod, pos, false)));
        });
    }

    private Answer command(JsonNode body) throws Exception {
        String id = body.path("id").asText();
        String command = body.path("befehl").asText();
        if (!id.matches("[\\w-]{1,40}") || !Commands.allowed(command)) return error(400, "Befehl nicht erlaubt");
        return inGameThread(() -> {
            if (!AltoClef.inGame()) return error(409, "Nicht im Spiel");
            mod.stopTasks(); // sonst haengt der alte Befehl am neuen
            order.start(id, command);
            String dimension = mod.getWorld().getRegistryKey().getValue().getPath();
            int need = Provisions.need(dimension);
            if (Provisions.fillUpFirst(command, StorageHelper.calculateInventoryFoodScore(), need)) {
                // U8.2: erst Vorrat auffuellen, dann den eigentlichen Auftrag ausfuehren.
                mod.runUserTask(new CollectFoodTask(need), () -> runOrder(mod, id, command));
            } else {
                runOrder(mod, id, command);
            }
            return ok(order.view());
        });
    }

    private Answer stop() throws Exception {
        return inGameThread(() -> {
            order.stop();
            mod.stopTasks();
            return ok(order.view());
        });
    }

    private void runOrder(AltoClef mod, String id, String command) {
        AltoClef.getCommandExecutor().execute(mod.getModSettings().getCommandPrefix() + command,
                () -> order.finish(id), problem -> order.fail(id, problem.getMessage()));
    }

    private Answer say(JsonNode body) throws Exception {
        String text = body.path("text").asText();
        String to = body.path("an").asText("");
        if (!Commands.chatOk(text) || !(to.isEmpty() || Commands.nameOk(to))) return error(400, "Text nicht erlaubt");
        return inGameThread(() -> {
            if (!AltoClef.inGame()) return error(409, "Nicht im Spiel");
            if (to.isEmpty()) mod.getMessageSender().enqueueChat(text, MessagePriority.TIMELY);
            else mod.getMessageSender().enqueueWhisper(to, text, MessagePriority.TIMELY);
            return ok(Map.of("ok", true));
        });
    }

    private Map<String, Object> state() {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("imSpiel", AltoClef.inGame());
        state.put("name", MinecraftClient.getInstance().getSession().getUsername());
        state.put("auftrag", order.view());
        if (!AltoClef.inGame()) return state;
        ClientPlayerEntity player = mod.getPlayer();
        state.put("pos", position(player.getPos()));
        state.put("dimension", mod.getWorld().getRegistryKey().getValue().getPath());
        state.put("leben", Math.round(player.getHealth() * 10) / 10.0);
        state.put("hunger", player.getHungerManager().getFoodLevel());
        state.put("schlaeft", player.isSleeping());
        Map<String, String> getragen = new LinkedHashMap<>();
        for (EquipmentSlot slot : new EquipmentSlot[]{EquipmentSlot.HEAD, EquipmentSlot.CHEST,
                EquipmentSlot.LEGS, EquipmentSlot.FEET}) {
            ItemStack stack = player.getEquippedStack(slot);
            if (!stack.isEmpty()) {
                String id = Registries.ITEM.getId(stack.getItem()).getPath();
                getragen.put(Gear.piece(id), id);
            }
        }
        state.put("getragen", getragen);
        ItemStack hand = player.getInventory().getStack(player.getInventory().selectedSlot);
        state.put("hand", hand.isEmpty() ? "" : Registries.ITEM.getId(hand.getItem()).getPath());
        state.put("essen", StorageHelper.calculateInventoryFoodScore());
        state.put("stuempfe", gg.kai.body.Forester.open(mod.getWorld(), player.getPos()).size()); // B4: noch nachzupflanzen
        state.put("ablage", gg.kai.body.StoreNearbyTask.lastStored() // B20.3: hier liegt, was er zuletzt ablegte
                .map(pos -> List.of(pos.getX(), pos.getY(), pos.getZ())).orElse(null));
        Map<String, Object> gestellt = null;
        BlockPos placed = gg.kai.body.PlaceLog.lastPos(); // B19.3: was er zuletzt hingesetzt hat
        if (placed != null) {
            gestellt = new LinkedHashMap<>();
            gestellt.put("pos", List.of(placed.getX(), placed.getY(), placed.getZ()));
            gestellt.put("block", gg.kai.body.PlaceLog.lastBlock());
        }
        state.put("gestellt", gestellt);
        Map<String, Object> getoetet = null;
        String killedMob = gg.kai.body.KillLog.lastMob(); // U3.3: was der letzte Toete-Befehl schaffte
        if (killedMob != null && !killedMob.isEmpty()) {
            getoetet = new LinkedHashMap<>();
            getoetet.put("mob", killedMob);
            getoetet.put("count", gg.kai.body.KillLog.lastCount());
        }
        state.put("getoetet", getoetet);
        Map<String, Object> tier = null;
        String reachedMob = gg.kai.body.TargetLog.lastMob(); // B2.3: welches Tier er zuletzt erreicht hat
        net.minecraft.util.math.BlockPos reachedPos = gg.kai.body.TargetLog.lastPos();
        if (reachedMob != null && !reachedMob.isEmpty() && reachedPos != null) {
            tier = new LinkedHashMap<>();
            tier.put("mob", reachedMob);
            tier.put("pos", List.of(reachedPos.getX(), reachedPos.getY(), reachedPos.getZ()));
        }
        state.put("tier", tier);
        state.put("spruenge", gg.kai.body.JumpLog.count()); // B2.4: gemessene Spruenge
        Map<String, Object> truheInhalt = null;
        String chestKind = gg.kai.body.ChestLog.lastKind(); // B9.3/B8.3: zuletzt gelesene oder sortierte Truhe
        net.minecraft.util.math.BlockPos chestPos = gg.kai.body.ChestLog.lastPos();
        if (!chestKind.isEmpty() && chestPos != null) {
            truheInhalt = new LinkedHashMap<>();
            truheInhalt.put("pos", List.of(chestPos.getX(), chestPos.getY(), chestPos.getZ()));
            truheInhalt.put("art", chestKind);
            truheInhalt.put("items", gg.kai.body.ChestLog.lastItems());
        }
        state.put("truhe_inhalt", truheInhalt);
        Map<String, Object> geerntet = null;
        String harvestedItem = gg.kai.body.ErnteLog.lastItem(); // B6.3
        if (harvestedItem != null && !harvestedItem.isEmpty()) {
            geerntet = new LinkedHashMap<>();
            geerntet.put("item", harvestedItem);
            geerntet.put("count", gg.kai.body.ErnteLog.lastCount());
        }
        state.put("geerntet", geerntet);
        Map<String, Object> gepflanzt = null;
        String plantedItem = gg.kai.body.PflanzLog.lastItem(); // B6.3
        if (plantedItem != null && !plantedItem.isEmpty()) {
            gepflanzt = new LinkedHashMap<>();
            gepflanzt.put("item", plantedItem);
            gepflanzt.put("count", gg.kai.body.PflanzLog.lastCount());
        }
        state.put("gepflanzt", gepflanzt);
        Map<String, Object> gearbeitet = null;
        String workKind = gg.kai.body.WorkLog.lastKind(); // B19.4
        if (!workKind.isEmpty()) {
            gearbeitet = new LinkedHashMap<>();
            gearbeitet.put("kind", workKind);
            gearbeitet.put("item", gg.kai.body.WorkLog.lastItem());
            gearbeitet.put("count", gg.kai.body.WorkLog.lastCount());
        }
        state.put("gearbeitet", gearbeitet);
        Map<String, Object> gebautMap = null;
        String builtArt = gg.kai.body.BuiltLog.lastKind(); // B12.3
        if (!builtArt.isEmpty()) {
            gebautMap = new LinkedHashMap<>();
            gebautMap.put("art", builtArt);
            gebautMap.put("item", gg.kai.body.BuiltLog.lastItem());
            List<List<Integer>> blocks = new ArrayList<>();
            for (net.minecraft.util.math.BlockPos p : gg.kai.body.BuiltLog.lastBlocks()) {
                blocks.add(List.of(p.getX(), p.getY(), p.getZ()));
            }
            gebautMap.put("count", blocks.size());
            gebautMap.put("blocks", blocks);
        }
        state.put("gebaut", gebautMap);
        Map<String, Object> portalMap = null;
        net.minecraft.util.math.BlockPos portal = gg.kai.body.PortalLog.lastPos(); // B10.3
        if (portal != null) {
            portalMap = new LinkedHashMap<>();
            portalMap.put("pos", List.of(portal.getX(), portal.getY(), portal.getZ()));
        }
        state.put("portal", portalMap);
        Map<String, Object> usedMap = null;
        net.minecraft.util.math.BlockPos used = gg.kai.body.UseLog.pos(); // B19.5
        if (used != null) {
            usedMap = new LinkedHashMap<>();
            usedMap.put("art", gg.kai.body.UseLog.art());
            usedMap.put("pos", List.of(used.getX(), used.getY(), used.getZ()));
        }
        state.put("benutzt", usedMap);
        Map<String, Object> villageMap = null;
        net.minecraft.util.math.BlockPos village = gg.kai.body.DiscoveryLog.village(); // B2.5
        if (village != null) {
            villageMap = new LinkedHashMap<>();
            villageMap.put("pos", List.of(village.getX(), village.getY(), village.getZ()));
        }
        state.put("dorf", villageMap);
        Map<String, Object> exploreMap = null;
        net.minecraft.util.math.BlockPos explored = gg.kai.body.DiscoveryLog.explored();
        if (explored != null) {
            exploreMap = new LinkedHashMap<>();
            exploreMap.put("pos", List.of(explored.getX(), explored.getY(), explored.getZ()));
            exploreMap.put("strecke", gg.kai.body.DiscoveryLog.distance());
        }
        state.put("erkundet", exploreMap);
        Map<String, Object> careMap = null;
        net.minecraft.util.math.BlockPos carePos = gg.kai.body.AnimalLog.pos(); // B7.4
        if (carePos != null) {
            careMap = new LinkedHashMap<>();
            careMap.put("art", gg.kai.body.AnimalLog.art());
            careMap.put("mob", gg.kai.body.AnimalLog.mob());
            careMap.put("count", gg.kai.body.AnimalLog.count());
            careMap.put("pos", List.of(carePos.getX(), carePos.getY(), carePos.getZ()));
        }
        state.put("tierarbeit", careMap);
        Map<String, Object> fishMap = null;
        net.minecraft.util.math.BlockPos fishPos = gg.kai.body.FishingLog.pos(); // M3.3
        if (fishPos != null) {
            fishMap = new LinkedHashMap<>();
            fishMap.put("item", gg.kai.body.FishingLog.item());
            fishMap.put("count", gg.kai.body.FishingLog.count());
            fishMap.put("pos", List.of(fishPos.getX(), fishPos.getY(), fishPos.getZ()));
        }
        state.put("geangelt", fishMap);
        Map<String, Object> tradeMap = null;
        net.minecraft.util.math.BlockPos tradePos = gg.kai.body.TradeLog.pos(); // M5.4
        if (tradePos != null) {
            tradeMap = new LinkedHashMap<>();
            tradeMap.put("item", gg.kai.body.TradeLog.item());
            tradeMap.put("count", gg.kai.body.TradeLog.count());
            tradeMap.put("pos", List.of(tradePos.getX(), tradePos.getY(), tradePos.getZ()));
        }
        state.put("gehandelt", tradeMap);
        Map<String, Object> enchantMap = null;
        net.minecraft.util.math.BlockPos enchantPos = gg.kai.body.EnchantLog.pos(); // M6.4
        if (enchantPos != null) {
            enchantMap = new LinkedHashMap<>();
            enchantMap.put("item", gg.kai.body.EnchantLog.item());
            enchantMap.put("count", gg.kai.body.EnchantLog.count());
            enchantMap.put("pos", List.of(enchantPos.getX(), enchantPos.getY(), enchantPos.getZ()));
        }
        state.put("verzaubert", enchantMap);
        Map<String, Object> brewMap = null;
        net.minecraft.util.math.BlockPos brewPos = gg.kai.body.BrewLog.pos(); // M8.4
        if (brewPos != null) {
            brewMap = new LinkedHashMap<>();
            brewMap.put("item", gg.kai.body.BrewLog.item());
            brewMap.put("count", gg.kai.body.BrewLog.count());
            brewMap.put("pos", List.of(brewPos.getX(), brewPos.getY(), brewPos.getZ()));
        }
        state.put("gebraut", brewMap);
        state.put("zeit", (int) (mod.getWorld().getTimeOfDay() % 24000)); // B21.3: Tageszeit
        List<String> online = new ArrayList<>();
        if (MinecraftClient.getInstance().getNetworkHandler() != null) {
            MinecraftClient.getInstance().getNetworkHandler().getPlayerList()
                    .forEach(entry -> online.add(entry.getProfile().getName()));
        }
        Collections.sort(online);
        state.put("online", online);
        state.put("abgelegt", gg.kai.body.StoreNearbyTask.lastCount());
        Map<String, Integer> inventory = new TreeMap<>();
        for (int i = 0; i < player.getInventory().size(); i++) count(inventory, player.getInventory().getStack(i));
        count(inventory, player.currentScreenHandler.getCursorStack()); // gerade mit der Maus gehalten
        state.put("inventar", inventory);
        Map<String, Object> nearby = new TreeMap<>();
        mod.getWorld().getPlayers().stream().filter(other -> other != player)
                .forEach(other -> nearby.put(other.getGameProfile().getName(), position(other.getPos())));
        state.put("spieler", nearby);
        List<String> tasks = new ArrayList<>();
        var chain = mod.getTaskRunner().getCurrentTaskChain();
        if (chain != null) chain.getTasks().forEach(task -> tasks.add(task.toString()));
        state.put("kette", tasks);
        return state;
    }

    private static void count(Map<String, Integer> inventory, ItemStack stack) {
        if (!stack.isEmpty()) {
            inventory.merge(Registries.ITEM.getId(stack.getItem()).getPath(), stack.getCount(), Integer::sum);
        }
    }

    private static List<Double> position(Vec3d pos) {
        return List.of(Math.round(pos.x * 10) / 10.0, Math.round(pos.y * 10) / 10.0, Math.round(pos.z * 10) / 10.0);
    }

    /** Was der Koerper besorgen kann und welche Gegenstaende dabei zaehlen: "log" sind alle Holzarten. */
    private static Map<String, List<String>> catalogue() {
        Map<String, List<String>> names = new TreeMap<>();
        for (String name : TaskCatalogue.resourceNames()) {
            names.put(name, Arrays.stream(TaskCatalogue.getItemMatches(name))
                    .map(item -> Registries.ITEM.getId(item).getPath()).toList());
        }
        return names;
    }

    private static <T> T inGameThread(Supplier<T> work) throws Exception {
        try {
            return MinecraftClient.getInstance().submit(work).get(5, TimeUnit.SECONDS);
        } catch (ExecutionException e) {
            throw e.getCause() instanceof Exception cause ? cause : e;
        }
    }

    private static JsonNode read(HttpExchange http) throws IOException {
        byte[] body = http.getRequestBody().readNBytes(MAX_BODY + 1);
        if (body.length > MAX_BODY) throw new IOException("zu lang");
        return JSON.readTree(body);
    }

    private static Answer ok(Object body) {
        return new Answer(200, body);
    }

    private static Answer error(int code, String problem) {
        return new Answer(code, Map.of("fehler", problem));
    }
}
