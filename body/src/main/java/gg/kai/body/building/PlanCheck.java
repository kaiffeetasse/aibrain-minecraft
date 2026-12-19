package gg.kai.body.building;

import gg.kai.body.decide.Blueprint;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import net.minecraft.item.Item;
import net.minecraft.item.Items;
import net.minecraft.registry.Registries;
import net.minecraft.util.Identifier;

/** Validate a plan against the real Minecraft 1.21.1 registry before it is shown or built. */
public final class PlanCheck {
    private PlanCheck() {
    }

    public static List<String> problems(Blueprint raw) {
        Blueprint plan = raw.withWood("oak"); // "{holz}_log" ist kein Block, die Holzart steht erst beim Bauen fest
        Set<String> states = new LinkedHashSet<>();
        for (int y = 0; y < plan.height(); y++) {
            for (int z = 0; z < plan.length(); z++) {
                for (int x = 0; x < plan.width(); x++) {
                    String block = plan.at(x, y, z);
                    if (block != null && !block.equals(Blueprint.AIR)) states.add(block);
                }
            }
        }
        List<String> problems = new ArrayList<>();
        for (String state : states) {
            try {
                PlanSchematic.parse(state);
            } catch (IllegalArgumentException invalid) {
                problems.add("unknown block in 1.21.1: " + Blueprint.id(state));
                continue;
            }
            String itemName = Blueprint.item(state);
            if (itemName != null) {
                Item item = Registries.ITEM.get(Identifier.of("minecraft", itemName));
                if (item == Items.AIR) problems.add("no item for block: " + Blueprint.id(state));
            }
        }
        return problems.stream().distinct().toList();
    }
}
