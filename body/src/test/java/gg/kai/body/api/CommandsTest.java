package gg.kai.body.api;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class CommandsTest {
    @Test
    void knowsTheCommandsOfTheBrain() {
        assertTrue(Commands.allowed("get log 64"));
        assertTrue(Commands.allowed("give Kai_1 oak_log 3"));
        assertTrue(Commands.allowed("goto 1 -60 3"));
        assertTrue(Commands.allowed("follow Kai"));
        assertTrue(Commands.allowed("food 20"));
    }

    @Test
    void buildsFromAPlan() {
        assertTrue(Commands.allowed("build hut 4 -60 -3"));
        assertTrue(Commands.allowed("build house 4 -60 -3 spruce"));
        assertFalse(Commands.allowed("build house 4 -60 -3; gamer"));
    }

    @Test
    void lightsAnArea() {
        assertTrue(Commands.allowed("light 16")); // B14.2
        assertFalse(Commands.allowed("light 16; gamer"));
    }

    @Test
    void protectsAPlayer() {
        assertTrue(Commands.allowed("protect Kai")); // B3
    }

    @Test
    void replantsTrees() {
        assertTrue(Commands.allowed("replant")); // B4
    }

    @Test
    void sleepsInABed() {
        assertTrue(Commands.allowed("sleep")); // U9.3
    }

    @Test
    void brewsAPotion() {
        assertTrue(Commands.allowed("brew healing_potion")); // M8.4
    }

    @Test
    void enchantsATool() {
        assertTrue(Commands.allowed("enchant iron_sword")); // M6.4
    }

    @Test
    void tradesWithAVillager() {
        assertTrue(Commands.allowed("trade")); // M5.4
    }

    @Test
    void goesFishing() {
        assertTrue(Commands.allowed("fish")); // M3.3
    }

    @Test
    void caresForAnimals() {
        assertTrue(Commands.allowed("breed cow")); // B7.4
        assertTrue(Commands.allowed("feed chicken"));
        assertTrue(Commands.allowed("tame wolf"));
    }

    @Test
    void findsAVillageAndExplores() {
        assertTrue(Commands.allowed("findvillage")); // B2.5
        assertTrue(Commands.allowed("explore"));
    }

    @Test
    void opensADoorAndPullsALever() {
        assertTrue(Commands.allowed("usedoor")); // B19.5
        assertTrue(Commands.allowed("uselever"));
    }

    @Test
    void buildsANetherPortal() {
        assertTrue(Commands.allowed("buildportal 1 -59 -3")); // B10.3
    }

    @Test
    void buildsAWallAndABridge() {
        assertTrue(Commands.allowed("buildwall 5 2 cobblestone 1 -60 1")); // B12.3
        assertTrue(Commands.allowed("buildbridge oak_planks 1 -61 1"));
    }

    @Test
    void digsAndFills() {
        assertTrue(Commands.allowed("digarea 1 -61 1 3 -61 3")); // B19.4
        assertTrue(Commands.allowed("clearstone"));
        assertTrue(Commands.allowed("fillhole dirt"));
    }

    @Test
    void worksTheField() {
        assertTrue(Commands.allowed("harvest")); // B6.3
        assertTrue(Commands.allowed("plantseeds wheat_seeds"));
    }

    @Test
    void looksInAndSortsAChest() {
        assertTrue(Commands.allowed("lookchest 1 -60 2")); // B9.3
        assertTrue(Commands.allowed("sortchest 1 -60 2")); // B8.3
    }

    @Test
    void jumpsOnRequest() {
        assertTrue(Commands.allowed("jump")); // B2.4
    }

    @Test
    void walksToAnAnimal() {
        assertTrue(Commands.allowed("gotomob cow")); // B2.3
    }

    @Test
    void killsARequestedMob() {
        assertTrue(Commands.allowed("kill cow 2")); // U3.3
    }

    @Test
    void placesABlockNextToIt() {
        assertTrue(Commands.allowed("place torch")); // B19.3
        assertTrue(Commands.allowed("place crafting_table"));
    }

    @Test
    void wearsAndHoldsEquipment() {
        assertTrue(Commands.allowed("wear")); // U12.5
        assertTrue(Commands.allowed("hold iron_sword"));
        assertTrue(Commands.allowed("takeoff helmet"));
        assertTrue(Commands.allowed("equip iron_chestplate"));
    }

    @Test
    void storesInAChest() {
        assertTrue(Commands.allowed("store log 64")); // B20.3
        assertFalse(Commands.allowed("deposit")); // legt alles ab, auch was er noch braucht
    }

    @Test
    void refusesEverythingElse() {
        assertFalse(Commands.allowed("gamer"));
        assertFalse(Commands.allowed("get log 1; gamer")); // mehrere Befehle in einem
        assertFalse(Commands.allowed("get log\ngamer"));
        assertFalse(Commands.allowed("@get log"));
        assertFalse(Commands.allowed(""));
        assertFalse(Commands.allowed(null));
    }

    @Test
    void chatCannotBecomeACommand() {
        assertTrue(Commands.chatOk("Fertig: 3 Holz."));
        assertFalse(Commands.chatOk("@get log 3")); // AltoClef faengt eigene Chatzeilen mit @ ab
        assertFalse(Commands.chatOk("/op Kai"));
        assertFalse(Commands.chatOk("a\nb"));
        assertFalse(Commands.chatOk("x".repeat(201)));
        assertFalse(Commands.chatOk(" "));
        assertTrue(Commands.nameOk("Kai_1"));
        assertFalse(Commands.nameOk("Kai x"));
        assertFalse(Commands.nameOk("@a"));
    }
}
