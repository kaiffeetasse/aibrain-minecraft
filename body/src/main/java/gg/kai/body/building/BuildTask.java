package gg.kai.body.building;

import adris.altoclef.AltoClef;
import adris.altoclef.TaskCatalogue;
import adris.altoclef.eventbus.EventBus;
import adris.altoclef.eventbus.Subscription;
import adris.altoclef.eventbus.events.BlockBrokenEvent;
import adris.altoclef.tasks.construction.DestroyBlockTask;
import adris.altoclef.tasks.movement.GetToBlockTask;
import adris.altoclef.tasksystem.Task;
import baritone.api.Settings;
import baritone.api.utils.input.Input;
import gg.kai.body.BuildGuard;
import gg.kai.body.decide.Attach;
import gg.kai.body.decide.Blueprint;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import net.minecraft.block.BlockState;
import net.minecraft.client.network.ClientPlayerEntity;
import net.minecraft.item.Item;
import net.minecraft.item.Items;
import net.minecraft.registry.Registries;
import net.minecraft.util.Hand;
import net.minecraft.util.Identifier;
import net.minecraft.util.hit.BlockHitResult;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Box;
import net.minecraft.util.math.Direction;
import net.minecraft.util.math.Vec3d;

/**
 * B11: Baut einen Bauplan an origin (Nordwest-Ecke unten). Erst Material holen, dann macht Baritone den Rohbau.
 * Was danach noch fehlt, auch Tueren und Fackeln, setzt der Koerper von Hand. Zuletzt baut er sein Geruest ab.
 * Gemeldet wird mit Zeilen "[bau] ...".
 */
public final class BuildTask extends Task {
    private static final int SCAFFOLD = 48;       // Erde fuer Geruest und Treppen nach oben
    private static final int TRIES = 3;           // so oft versucht er einen Block von Hand
    private static final int MARGIN = 4;          // so weit um den Plan herum steht das Geruest
    private static final long STALL_MS = 30_000;  // so lange darf Baritone ohne neuen richtigen Block bauen
    private static final int ROUNDS = 2;          // so oft nach dem Geruestabbau noch einmal nachbessern

    private enum Phase { MATERIAL, ROUGH, HAND, SCAFFOLD, DONE }

    private final Blueprint plan;
    private final BlockPos origin;
    private final Map<String, Integer> need;
    private Phase phase = Phase.MATERIAL;
    private PlanSchematic rough;
    private PlanSchematic whole; // alle Sollbloecke, einmal geparst
    private boolean started;
    private int best;
    private long progress;
    private int rounds;
    private String failure;
    private BlockPos working;
    private int workTries;
    private boolean aimed;
    private boolean centering;
    private boolean walking;
    private int breakTicks;
    private BlockPos standing;
    private int centerTicks;
    private long walkSince;
    private final Set<BlockPos> badStands = new HashSet<>();
    private static final long WALK_MS = 20_000;
    /** Bis zum Klickpunkt. Der Server erlaubt 4,5 plus 1 bis zum Block, Luft nach oben fuer die Rundung. */
    private static final double REACH = 4.9;
    private static final long IDLE_MS = 180_000;
    private long lastPlaced;
    private final Set<BlockPos> unreachable = new HashSet<>();
    private Task destroying;
    private final Set<BlockPos> skipped = new HashSet<>();
    private List<Item> throwaways;
    private List<String> ignored;
    private Integer fall;
    private Boolean layers, topDown;
    private Integer layerHeight;
    private Subscription<BlockBrokenEvent> watch;

    public BuildTask(Blueprint plan, BlockPos origin) {
        this.plan = plan;
        this.origin = origin;
        need = plan.materials();
    }

    @Override
    protected void onStart() {
        AltoClef mod = AltoClef.getInstance();
        Settings settings = mod.getClientBaritoneSettings();
        throwaways = new ArrayList<>(settings.acceptableThrowawayItems.value);
        ignored = new ArrayList<>(settings.buildIgnoreProperties.value);
        fall = settings.maxFallHeightNoWater.value;
        layers = settings.buildInLayers.value;
        topDown = settings.layerOrder.value;
        layerHeight = settings.layerHeight.value;
        settings.acceptableThrowawayItems.value = new ArrayList<>(List.of(Items.DIRT)); // nie Stein aus dem Plan
        settings.buildIgnoreProperties.value = new ArrayList<>(PlanSchematic.IGNORED);
        // Nach dem Rohbau steht er oft auf dem Dach. Ohne Sprung findet er nur den Weg durch die eigene Wand.
        settings.maxFallHeightNoWater.value = Math.max(fall, plan.height() + 2);
        // Schicht fuer Schicht von unten: sonst kommt das Dach vor den Eckpfosten, und darunter kommt er nicht mehr hin.
        settings.buildInLayers.value = true;
        settings.layerOrder.value = false;
        settings.layerHeight.value = 1;
        try {
            rough = new PlanSchematic(plan, false);
            whole = new PlanSchematic(plan, true);
        } catch (IllegalArgumentException invalid) {
            failure = invalid.getMessage();
            System.out.println("[bau] Gescheitert ungueltiger Plan: " + failure);
            phase = Phase.DONE;
            return;
        }
        BuildGuard.building(this::keep);
        mod.getBehaviour().push();
        mod.getBehaviour().avoidBlockPlacing(this::keepFree);
        watch = EventBus.subscribe(BlockBrokenEvent.class, evt -> {
            BlockPos local = evt.blockPos.subtract(origin);
            if (plan.at(local.getX(), local.getY(), local.getZ()) != null) {
                System.out.println("[bau] abgebaut " + local.toShortString() + " in " + phase);
            }
        });
        System.out.println("[bau] Start " + plan.title() + " bei " + origin.toShortString() + ", braucht " + need);
    }

    @Override
    protected Task onTick() {
        AltoClef mod = AltoClef.getInstance();
        switch (phase) {
            case MATERIAL -> {
                for (Map.Entry<String, Integer> entry : need.entrySet()) {
                    Item item = item(entry.getKey());
                    if (mod.getItemStorage().getItemCount(item) < entry.getValue()) {
                        setDebugState("hole " + entry.getValue() + " " + entry.getKey());
                        return TaskCatalogue.getItemTask(item, entry.getValue());
                    }
                }
                if (mod.getItemStorage().getItemCount(Items.DIRT) < SCAFFOLD) {
                    setDebugState("hole Erde fuer das Geruest");
                    return TaskCatalogue.getItemTask(Items.DIRT, SCAFFOLD);
                }
                next(Phase.ROUGH);
            }
            case ROUGH -> {
                return rough(mod);
            }
            case HAND -> {
                return hand(mod);
            }
            case SCAFFOLD -> {
                List<BlockPos> scaffold = scaffold(mod);
                if (!scaffold.isEmpty()) return unscaffold(mod, scaffold);
                int wrong = wrong(mod, whole).size();
                if (wrong > 0 && rounds++ < ROUNDS) {
                    System.out.println("[bau] nach dem Geruest noch falsch: " + wrong);
                    next(Phase.HAND);
                    return null;
                }
                if (wrong > 0) {
                    fail("am Ende " + wrong + " Bloecke falsch: " + describe(mod, wrong(mod, whole)));
                } else {
                    System.out.println("[bau] Fertig " + plan.title());
                    next(Phase.DONE);
                }
            }
            case DONE -> {
            }
        }
        return null;
    }

    /** Baritone baut die Masse. Ist er fertig, haengt er oder gibt er auf, geht es von Hand weiter. */
    private Task rough(AltoClef mod) {
        var builder = mod.getClientBaritone().getBuilderProcess();
        if (!started) {
            builder.build("blockmate-rohbau", rough, origin);
            started = true;
            best = Integer.MAX_VALUE;
            progress = System.currentTimeMillis();
            setDebugState("Rohbau");
            return null;
        }
        if (builder.isActive() && !builder.isPaused() && !stalled(mod)) return null;
        if (builder.isActive()) builder.onLostControl();
        List<BlockPos> wrong = wrong(mod, rough);
        System.out.println("[bau] ROUGH beendet, falsch: " + wrong.size()
                + (wrong.isEmpty() ? "" : ", z.B. " + describe(mod, wrong)));
        next(Phase.HAND);
        return null;
    }

    /** Baritone haengt manchmal ohne Meldung. Kommt eine Minute lang kein richtiger Block dazu, ist Schluss. */
    private boolean stalled(AltoClef mod) {
        if (mod.getWorld().getTime() % 20 != 0) return false;
        int wrong = wrong(mod, rough).size();
        long now = System.currentTimeMillis();
        if (wrong < best) {
            best = wrong;
            progress = now;
            return false;
        }
        if (now - progress < STALL_MS) return false;
        System.out.println("[bau] Stillstand im Rohbau");
        return true;
    }

    /** Ein Feld nach dem anderen: Falsches abbauen, Fehlendes hinstellen, ausrichten, an die richtige Flaeche klicken. */
    private Task hand(AltoClef mod) {
        if (lastPlaced == 0) lastPlaced = System.currentTimeMillis();
        if (System.currentTimeMillis() - lastPlaced > IDLE_MS) {
            fail("drei Minuten kein Block gesetzt, zuletzt bei " + (working == null ? "-" : describe(mod, List.of(working))));
            return null;
        }
        BlockPos target = nextWrong(mod);
        if (target == null) {
            if (!skipped.isEmpty()) {
                fail("kein Halt fuer " + describe(mod, new ArrayList<>(skipped)));
                return null;
            }
            System.out.println("[bau] HAND beendet");
            next(Phase.SCAFFOLD);
            return null;
        }
        if (!target.equals(working)) {
            working = target;
            workTries = 0;
            aimed = false;
            destroying = null;
            standing = null;
            centerTicks = 0;
            badStands.clear();
            walkSince = System.currentTimeMillis();
        }
        if (workTries >= TRIES) {
            fail("von Hand geht es nicht: " + describe(mod, List.of(target)));
            return null;
        }
        BlockState have = mod.getWorld().getBlockState(target);
        String block = plan.at(target.getX() - origin.getX(), target.getY() - origin.getY(), target.getZ() - origin.getZ());
        String haveId = Blueprint.id(Registries.BLOCK.getId(have.getBlock()).toString());
        boolean tilling = Blueprint.id(block).equals("farmland") && haveId.equals("dirt");
        if (!tilling && !have.isAir() && !have.isReplaceable()) {
            if (destroying == null || destroying.isFinished()) { // nur ein neuer Anlauf zaehlt
                workTries++;
                lastPlaced = System.currentTimeMillis(); // Abbauen ist auch Fortschritt
                destroying = new DestroyBlockTask(target);
            }
            setDebugState("baue falschen Block ab bei " + target.toShortString());
            return destroying;
        }
        destroying = null;
        Attach how = tilling ? new Attach(0, 0, 0, "up", null, 0, 1, false) : Attach.of(block);
        if (how == null) how = Attach.place(block, solid(mod, target));
        String itemName = tilling ? "wooden_hoe" : Blueprint.item(block);
        if (how == null) { // haelt noch nicht, vielleicht nach einem anderen Block
            skipped.add(target);
            working = null;
            return null;
        }
        ClientPlayerEntity player = mod.getPlayer();
        BlockPos stand = stand(mod, target, how, player);
        if (stand == null) {
            fail("kein Platz zum Stehen bei " + describe(mod, List.of(target)));
            return null;
        }
        if (walkOff(mod, player, stand)) {
            aimed = false;
            return null;
        }
        if (!arrived(player, stand)) {
            aimed = false;
            if (System.currentTimeMillis() - walkSince > WALK_MS) { // dorthin findet er nicht: anderer Platz
                System.out.println("[bau] komme nicht nach " + stand.subtract(origin).toShortString() + " fuer "
                        + target.subtract(origin).toShortString());
                badStands.add(stand);
                standing = null;
                walkSince = System.currentTimeMillis();
                workTries++;
                return null;
            }
            setDebugState("gehe zu " + stand.toShortString() + " fuer " + Blueprint.id(block) + " bei "
                    + target.subtract(origin).toShortString() + ", stehe bei " + player.getBlockPos().subtract(origin).toShortString());
            return new GetToBlockTask(stand);
        }
        // Ragt er ins Zielfeld, laesst Minecraft dort keinen Block zu: schleichend zur Mitte seines Feldes ruecken.
        Box cell = new Box(target);
        if (Blueprint.id(block).endsWith("_door")) cell = cell.union(new Box(target.up()));
        if (player.getBoundingBox().intersects(cell)) {
            if (++centerTicks > 40) { // kommt nicht zur Mitte, etwa weil der Boden fehlt: anderer Platz
                System.out.println("[bau] komme nicht zur Mitte von " + stand.subtract(origin).toShortString());
                releaseMoves(mod);
                badStands.add(stand);
                standing = null;
                workTries++;
                return null;
            }
            Vec3d to = Vec3d.ofBottomCenter(stand).subtract(player.getPos());
            player.setYaw((float) Math.toDegrees(Math.atan2(-to.x, to.z)));
            mod.getInputControls().hold(Input.SNEAK);
            mod.getInputControls().hold(Input.MOVE_FORWARD);
            centering = true;
            aimed = false;
            setDebugState("ruecke zur Mitte von " + stand.toShortString());
            return null;
        }
        if (centering) releaseMoves(mod);
        BlockPos support = target.add(how.supportX(), how.supportY(), how.supportZ());
        Direction side = Direction.byName(how.side());
        Vec3d hit = Vec3d.ofCenter(support).add(Vec3d.of(side.getVector()).multiply(0.5));
        if (how.high()) hit = hit.add(0, 0.25, 0);
        if (!aimed) {
            Vec3d to = hit.subtract(player.getEyePos());
            float yaw = how.look() != null ? Direction.byName(how.look()).asRotation()
                    : (float) Math.toDegrees(Math.atan2(-to.x, to.z));
            float pitch = (float) -Math.toDegrees(Math.atan2(to.y, Math.hypot(to.x, to.z)));
            mod.getClientBaritone().getPathingBehavior().cancelEverything();
            player.setYaw(yaw);
            player.setPitch(pitch);
            mod.getSlotHandler().forceEquipItem(item(itemName));
            aimed = true; // erst im naechsten Tick klicken, damit der Server die Blickrichtung schon kennt
            setDebugState("ziele auf " + support.toShortString() + " " + side);
            return null;
        }
        Item holding = item(itemName);
        if (player.getMainHandStack().getItem() != holding) { // Ausruesten dauert einen Moment
            mod.getSlotHandler().forceEquipItem(holding);
            setDebugState("nehme " + holding + " in die Hand");
            return null;
        }
        String id = Blueprint.id(block);
        var result = id.equals("water") || id.equals("lava")
                ? mod.getController().interactItem(player, Hand.MAIN_HAND)
                : mod.getController().interactBlock(player, Hand.MAIN_HAND, new BlockHitResult(hit, side, support, false));
        player.swingHand(Hand.MAIN_HAND);
        System.out.println("[bau] setze " + block + " bei " + target.subtract(origin).toShortString() + " von "
                + stand.subtract(origin).toShortString() + " an " + support.subtract(origin).toShortString() + " " + side
                + ": " + result);
        aimed = false;
        workTries++;
        if (result.isAccepted()) lastPlaced = System.currentTimeMillis();
        skipped.clear(); // ein neuer Block kann anderen Halt geben
        return null;
    }

    /**
     * Was als Naechstes dran ist: zuerst Falsches, das im Weg steht, dann von unten nach oben, Tueren zuletzt.
     * Felder ohne Halt kommen spaeter wieder dran.
     */
    private BlockPos nextWrong(AltoClef mod) {
        if (working != null && !skipped.contains(working)) { // beim Ziel bleiben, sonst pendelt er (im Labor gesehen)
            BlockPos local = working.subtract(origin);
            String wanted = plan.at(local.getX(), local.getY(), local.getZ());
            if (wanted != null && !wanted.equals(Blueprint.AIR) && !matches(mod, working)) return working;
        }
        BlockPos door = null;
        BlockPos best = null;
        boolean bestLate = false;
        int bestY = 0;
        Vec3d here = mod.getPlayer().getPos();
        Box body = mod.getPlayer().getBoundingBox();
        BlockPos occupied = null;
        for (Blueprint.Step step : plan.order()) {
            if (step.block().contains("half=upper") || step.block().contains("part=head")) continue;
            BlockPos pos = origin.add(step.x(), step.y(), step.z());
            if (skipped.contains(pos) || matches(mod, pos)) continue;
            if (Blueprint.id(step.block()).endsWith("_door")) {
                if (door == null) door = pos;
                continue;
            }
            if (best != null && (step.late() != bestLate || step.y() != bestY)) break; // order() ist danach sortiert
            if (body.intersects(new Box(pos))) { // wo er selbst steht, kommt spaeter dran
                if (occupied == null) occupied = pos;
                continue;
            }
            if (best == null || pos.getSquaredDistance(here) < best.getSquaredDistance(here)) { // der naechste zuerst
                best = pos;
                bestLate = step.late();
                bestY = step.y();
            }
        }
        if (best != null) return best;
        if (occupied != null) return occupied;
        if (door != null) return door;
        for (BlockPos pos : wrong(mod, whole)) { // Geruest oder Fremdes, wo Luft hingehoert
            if (whole.get(pos.getX() - origin.getX(), pos.getY() - origin.getY(), pos.getZ() - origin.getZ()).isAir()
                    && !skipped.contains(pos)) return pos;
        }
        return null;
    }

    private boolean matches(AltoClef mod, BlockPos pos) {
        BlockPos local = pos.subtract(origin);
        return PlanSchematic.matches(mod.getWorld().getBlockState(pos), whole.get(local.getX(), local.getY(), local.getZ()));
    }

    /** Richtungen, in denen ein Block steht, an den man klicken kann, ohne ihn zu benutzen. */
    private static Set<String> solid(AltoClef mod, BlockPos target) {
        Set<String> solid = new HashSet<>();
        for (Direction direction : Direction.values()) {
            BlockState state = mod.getWorld().getBlockState(target.offset(direction));
            String id = Registries.BLOCK.getId(state.getBlock()).getPath();
            boolean usable = id.endsWith("_door") || id.endsWith("_trapdoor") || id.endsWith("_gate")
                    || id.contains("chest") || id.endsWith("table") || id.endsWith("_bed");
            if (!state.isAir() && !state.isReplaceable() && !usable) solid.add(direction.getName());
        }
        return solid;
    }

    /**
     * Wo er zum Setzen steht: vorgegeben (Tuer, Fackel) oder neben dem Ziel, lieber schon erreichbar als auf Geruest.
     * Steht er spaeter einem Block im Weg, geht er dann eben weiter.
     */
    private BlockPos stand(AltoClef mod, BlockPos target, Attach how, ClientPlayerEntity player) {
        List<BlockPos> columns = new ArrayList<>();
        if (how.standX() != 0 || how.standZ() != 0) {
            columns.add(target.add(how.standX(), 0, how.standZ()));
        } else {
            for (int dx = -4; dx <= 4; dx++) { // bis vier weit: Giebel baut er vom Boden oder vom Dach aus
                for (int dz = -4; dz <= 4; dz++) {
                    int ring = Math.abs(dx) + Math.abs(dz);
                    if (ring >= 1 && ring <= 4) columns.add(target.add(dx, 0, dz));
                }
            }
        }
        BlockPos support = target.add(how.supportX(), how.supportY(), how.supportZ());
        Vec3d hit = Vec3d.ofCenter(support).add(Vec3d.of(Direction.byName(how.side()).getVector()).multiply(0.5));
        if (standing != null && usable(mod, standing, support, hit)) return standing;
        BlockPos best = null;
        double bestScore = Double.MAX_VALUE;
        BlockPos fallback = null;
        for (BlockPos column : columns) {
            int ring = Math.abs(column.getX() - target.getX()) + Math.abs(column.getZ() - target.getZ());
            for (int dy = -6; dy <= 2; dy++) { // Minecraft prueft nur die Reichweite, nicht die Sicht
                BlockPos feet = column.up(dy);
                if (!free(mod, feet) || !free(mod, feet.up()) || feet.equals(support) || feet.up().equals(support)) continue;
                if (badStands.contains(feet) || solidInPlan(feet) || solidInPlan(feet.up())) continue;
                if (Vec3d.ofBottomCenter(feet).add(0, 1.62, 0).distanceTo(hit) > REACH) continue;
                if (!floor(mod, feet.down())) {
                    if (dy == 0 && ring == 1 && fallback == null && !keepFree(feet.down())) fallback = feet; // Baritone baut Geruest
                    continue;
                }
                // lieber draussen (ins Haus nur durch die Tuer), lieber tief (nicht auf dem Dach), nah am Ziel und dort,
                // wo er schon ist
                double score = (inside(column) ? 30 : 0) + ring * 2 + Math.max(0, feet.getY() - origin.getY()) * 1.5
                        + Math.sqrt(feet.getSquaredDistance(player.getPos())) * 0.5;
                if (score < bestScore) {
                    bestScore = score;
                    best = feet;
                }
            }
        }
        standing = best != null ? best : fallback;
        return standing;
    }

    private void releaseMoves(AltoClef mod) {
        mod.getInputControls().release(Input.MOVE_FORWARD);
        mod.getInputControls().release(Input.SNEAK);
        centering = false;
        centerTicks = 0;
    }

    /** Dort kann er stehen und von dort aus klicken. */
    private boolean usable(AltoClef mod, BlockPos feet, BlockPos support, Vec3d hit) {
        return free(mod, feet) && free(mod, feet.up()) && !feet.equals(support) && !feet.up().equals(support)
                && !badStands.contains(feet) && !solidInPlan(feet) && !solidInPlan(feet.up()) && floor(mod, feet.down())
                && Vec3d.ofBottomCenter(feet).add(0, 1.62, 0).distanceTo(hit) <= REACH;
    }

    /** Hier soll spaeter ein Block hin: nicht draufstellen, sonst steht er sich selbst im Weg. */
    private boolean solidInPlan(BlockPos pos) {
        BlockPos local = pos.subtract(origin);
        String wanted = plan.at(local.getX(), local.getY(), local.getZ());
        return wanted != null && !wanted.equals(Blueprint.AIR);
    }

    /** Darauf kann er stehen: volle Bloecke, Treppen, Stufen. Keine Scheiben, Zaeune, Tueren. */
    private static boolean floor(AltoClef mod, BlockPos pos) {
        BlockState state = mod.getWorld().getBlockState(pos);
        if (state.isSolidBlock(mod.getWorld(), pos)) return true;
        String id = Registries.BLOCK.getId(state.getBlock()).getPath();
        return id.endsWith("_stairs") || id.endsWith("_slab");
    }

    /** Angekommen, auch wenn er auf der unteren Haelfte einer Treppe steht. */
    private static boolean arrived(ClientPlayerEntity player, BlockPos stand) {
        return player.isOnGround() && Math.abs(player.getX() - (stand.getX() + 0.5)) < 0.5
                && Math.abs(player.getZ() - (stand.getZ() + 0.5)) < 0.5
                && player.getY() > stand.getY() - 0.6 && player.getY() < stand.getY() + 0.3;
    }

    /**
     * Vom eigenen Dach findet Baritone im Bau keinen Weg nach unten (im Labor gemessen, Ursache offen). Dann wie ein
     * Spieler: zur naechsten Kante laufen und hinunterspringen.
     */
    private boolean walkOff(AltoClef mod, ClientPlayerEntity player, BlockPos stand) {
        BlockPos local = player.getBlockPos().subtract(origin);
        boolean over = local.getX() >= -1 && local.getX() <= plan.width() && local.getZ() >= -1 && local.getZ() <= plan.length();
        boolean high = player.getBlockY() - stand.getY() >= 3 && local.getY() >= 3;
        if (!over || !high) {
            if (walking) {
                mod.getInputControls().release(Input.MOVE_FORWARD);
                walking = false;
            }
            return false;
        }
        int[][] exits = {{-3, local.getZ()}, {plan.width() + 2, local.getZ()}, {local.getX(), -3}, {local.getX(), plan.length() + 2}};
        int[] exit = exits[0];
        for (int[] candidate : exits) {
            if (Math.abs(candidate[0] - local.getX()) + Math.abs(candidate[1] - local.getZ())
                    < Math.abs(exit[0] - local.getX()) + Math.abs(exit[1] - local.getZ())) exit = candidate;
        }
        Vec3d to = Vec3d.ofBottomCenter(origin.add(exit[0], 0, exit[1])).subtract(player.getPos());
        mod.getClientBaritone().getPathingBehavior().cancelEverything();
        player.setYaw((float) Math.toDegrees(Math.atan2(-to.x, to.z)));
        mod.getInputControls().hold(Input.MOVE_FORWARD);
        if (player.horizontalCollision) mod.getInputControls().tryPress(Input.JUMP); // Geruest im Weg
        walking = true;
        setDebugState("springe vom Dach Richtung " + exit[0] + " " + exit[1]);
        return true;
    }

    /** Innenraum und Eingang: unten steht ein Block aus dem Plan, darueber will er Luft. */
    private boolean inside(BlockPos column) {
        BlockPos local = column.subtract(origin);
        String floor = plan.at(local.getX(), 0, local.getZ());
        return floor != null && !floor.equals(Blueprint.AIR) && Blueprint.AIR.equals(plan.at(local.getX(), 1, local.getZ()));
    }

    private static boolean free(AltoClef mod, BlockPos pos) {
        BlockState state = mod.getWorld().getBlockState(pos);
        return state.isAir() || state.isReplaceable();
    }

    private void fail(String why) {
        failure = why;
        System.out.println("[bau] Gescheitert " + why);
        next(Phase.DONE);
    }

    private void next(Phase next) {
        phase = next;
        started = false;
        working = null;
        skipped.clear();
        lastPlaced = 0;
    }

    /** Felder, die nicht wie im Schema stehen. */
    private List<BlockPos> wrong(AltoClef mod, PlanSchematic schematic) {
        List<BlockPos> wrong = new ArrayList<>();
        for (int y = 0; y < schematic.heightY(); y++) {
            for (int z = 0; z < schematic.lengthZ(); z++) {
                for (int x = 0; x < schematic.widthX(); x++) {
                    BlockPos pos = origin.add(x, y, z);
                    if (!PlanSchematic.matches(mod.getWorld().getBlockState(pos), schematic.get(x, y, z))) wrong.add(pos);
                }
            }
        }
        return wrong;
    }

    private String describe(AltoClef mod, List<BlockPos> cells) {
        List<String> parts = new ArrayList<>();
        for (BlockPos pos : cells.subList(0, Math.min(4, cells.size()))) {
            BlockPos local = pos.subtract(origin);
            parts.add(local.getX() + " " + local.getY() + " " + local.getZ() + " "
                    + Blueprint.id(Registries.BLOCK.getId(mod.getWorld().getBlockState(pos).getBlock()).toString())
                    + "->" + Blueprint.id(String.valueOf(plan.at(local.getX(), local.getY(), local.getZ()))));
        }
        return String.join("; ", parts);
    }

    /** Selbst gesetzte Bloecke um den Plan herum, die nicht zum Plan gehoeren: oben zuerst, dann die naechsten. */
    private List<BlockPos> scaffold(AltoClef mod) {
        BlockPos from = origin.add(-MARGIN, -1, -MARGIN);
        BlockPos to = origin.add(plan.width() + MARGIN, plan.height() + MARGIN, plan.length() + MARGIN);
        List<BlockPos> found = new ArrayList<>();
        for (BlockPos pos : BuildGuard.ownWithin(from, to)) {
            BlockPos local = pos.subtract(origin);
            String wanted = plan.at(local.getX(), local.getY(), local.getZ());
            if ((wanted == null || wanted.equals(Blueprint.AIR)) && !mod.getWorld().getBlockState(pos).isAir()) found.add(pos);
        }
        Vec3d here = mod.getPlayer().getPos();
        found.sort(Comparator.<BlockPos>comparingInt(pos -> -pos.getY()).thenComparingDouble(pos -> pos.getSquaredDistance(here)));
        return found;
    }

    /**
     * Geruest abbauen wie ein Spieler: unten in Reichweite hinstellen, hinschauen, abbauen. Baritone findet im Bau
     * nicht immer hinauf (im Labor gemessen), am Boden aber jeden Weg.
     */
    private Task unscaffold(AltoClef mod, List<BlockPos> scaffold) {
        ClientPlayerEntity player = mod.getPlayer();
        BlockPos block = null;
        BlockPos stand = null;
        for (BlockPos candidate : scaffold) {
            if (unreachable.contains(candidate)) continue;
            stand = reach(mod, candidate, scaffold);
            if (stand != null) {
                block = candidate;
                break;
            }
        }
        if (block == null) {
            fail("Geruest nicht erreichbar: " + describe(mod, scaffold));
            return null;
        }
        if (!block.equals(working)) {
            working = block;
            workTries = 0;
            breakTicks = 0;
            badStands.clear();
            walkSince = System.currentTimeMillis();
        }
        if (walkOff(mod, player, stand)) return null;
        if (!arrived(player, stand)) {
            if (System.currentTimeMillis() - walkSince > WALK_MS) { // dorthin findet er nicht: anderer Platz
                System.out.println("[bau] komme nicht nach " + stand.subtract(origin).toShortString() + " fuer Geruest");
                badStands.add(stand);
                walkSince = System.currentTimeMillis();
                if (++workTries >= TRIES) unreachable.add(block);
                return null;
            }
            setDebugState("gehe zu " + stand.toShortString() + " fuer Geruest bei " + block.subtract(origin).toShortString());
            return new GetToBlockTask(stand);
        }
        Vec3d to = Vec3d.ofCenter(block).subtract(player.getEyePos());
        player.setYaw((float) Math.toDegrees(Math.atan2(-to.x, to.z)));
        player.setPitch((float) -Math.toDegrees(Math.atan2(to.y, Math.hypot(to.x, to.z))));
        mod.getClientBaritone().getPathingBehavior().cancelEverything();
        Direction side = Direction.getFacing(-to.x, -to.y, -to.z);
        if (breakTicks++ == 0) mod.getController().attackBlock(block, side);
        mod.getController().updateBlockBreakingProgress(block, side);
        player.swingHand(Hand.MAIN_HAND);
        setDebugState("baue Geruest ab bei " + block.subtract(origin).toShortString());
        if (breakTicks > 100) { // fuenf Sekunden ohne Erfolg
            breakTicks = 0;
            if (++workTries >= TRIES) unreachable.add(block);
        }
        return null;
    }

    /** Fester Stand mit freiem Kopf, von dem aus der Block in Reichweite ist. Lieber nicht auf Geruest, lieber tief. */
    private BlockPos reach(AltoClef mod, BlockPos block, List<BlockPos> scaffold) {
        BlockPos best = null;
        double bestScore = Double.MAX_VALUE;
        Vec3d here = mod.getPlayer().getPos();
        for (int dx = -3; dx <= 3; dx++) {
            for (int dz = -3; dz <= 3; dz++) {
                for (int dy = -6; dy <= 1; dy++) {
                    BlockPos feet = block.add(dx, dy, dz);
                    if (feet.equals(block) || feet.up().equals(block) || feet.down().equals(block)) continue;
                    if (!free(mod, feet) || !free(mod, feet.up())) continue;
                    if (!floor(mod, feet.down())) continue;
                    if (Vec3d.ofBottomCenter(feet).add(0, 1.62, 0).distanceTo(Vec3d.ofCenter(block)) > REACH) continue;
                    if (badStands.contains(feet)) continue;
                    BlockPos local = feet.subtract(origin);
                    if (plan.at(local.getX(), local.getY(), local.getZ()) != null && !Blueprint.AIR.equals(plan.at(local.getX(), local.getY(), local.getZ()))) continue;
                    double score = feet.getY() * 4 + (scaffold.contains(feet.down()) ? 50 : 0) + (inside(feet) ? 30 : 0)
                            + Math.sqrt(feet.getSquaredDistance(here)) * 0.1;
                    if (score < bestScore) {
                        bestScore = score;
                        best = feet;
                    }
                }
            }
        }
        return best;
    }

    /**
     * Kein Geruest in Bloecken des Plans (es muss spaeter wieder weg, und Baritone setzt es beim naechsten Weg gleich
     * wieder hin, im Labor gesehen) und nicht innen oder im Eingang (sperrt ihn aus). Aussen darf es stehen.
     */
    private boolean keepFree(BlockPos pos) {
        BlockPos local = pos.subtract(origin);
        String wanted = plan.at(local.getX(), local.getY(), local.getZ());
        return wanted != null && (!wanted.equals(Blueprint.AIR) || inside(pos));
    }

    /** Steht hier schon der richtige Block aus dem Plan? Dann bleibt er stehen. */
    private boolean keep(BlockPos pos) {
        BlockPos local = pos.subtract(origin);
        var wanted = whole.get(local.getX(), local.getY(), local.getZ());
        if (wanted == null || wanted.isAir()) return false;
        var world = AltoClef.getInstance().getWorld();
        return world != null && PlanSchematic.matches(world.getBlockState(pos), wanted);
    }

    private static Item item(String name) {
        return Registries.ITEM.get(Identifier.of("minecraft", name));
    }

    @Override
    protected void onStop(Task interruptTask) {
        AltoClef mod = AltoClef.getInstance();
        mod.getClientBaritone().getBuilderProcess().onLostControl();
        if (centering || walking) {
            mod.getInputControls().release(Input.MOVE_FORWARD);
            mod.getInputControls().release(Input.SNEAK);
        }
        BuildGuard.building(null);
        mod.getBehaviour().pop();
        if (watch != null) EventBus.unsubscribe(watch);
        Settings settings = mod.getClientBaritoneSettings();
        if (throwaways != null) settings.acceptableThrowawayItems.value = throwaways;
        if (ignored != null) settings.buildIgnoreProperties.value = ignored;
        if (fall != null) settings.maxFallHeightNoWater.value = fall;
        if (layers != null) settings.buildInLayers.value = layers;
        if (topDown != null) settings.layerOrder.value = topDown;
        if (layerHeight != null) settings.layerHeight.value = layerHeight;
    }

    @Override
    public boolean isFinished() {
        return phase == Phase.DONE;
    }

    public String failure() {
        return failure;
    }

    @Override
    protected boolean isEqual(Task other) {
        return other instanceof BuildTask task && task.plan == plan && task.origin.equals(origin);
    }

    @Override
    protected String toDebugString() {
        return "Baue " + plan.title() + " (" + phase + ")";
    }
}
