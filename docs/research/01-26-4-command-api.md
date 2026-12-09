# R1 · Minecraft 26.4: Command-API und zwei weitere Brüche

**Frage:** Was ändert sich in 26.4 für Server-Mods, das unseren Port blockiert (OPS-8)?
**Stand:** 2026-12-09, belegt am echten Jar `minecraft-merged-deobf-26.4.jar` (Fabric-Loom-Cache)
und am grünen Build `8734cb5`.

## Befunde (mit Quelle)

### 1. Argument-Typen sind Wrapper-Klassen
`javap net.minecraft.commands.arguments.StringArgument` (26.4-Jar):

```
public abstract class StringArgument extends BrigadierWrapperArgument<String, StringArgumentType> {
  public static ArgumentType<String> word();
  public static ArgumentType<String> string();
  public static ArgumentType<String> greedyString();
  public static String getString(CommandContext<?>, String);
}
```

`StringArgumentType.word()` existiert als Klasse nicht mehr im Command-Paket; der Server wirft beim
Registrieren `UnsupportedOperationException: Invalid argument type: string()`.
Gleiches Muster für Zahlen: `IntegerArgument.getInteger(ctx, name)` (statt `IntegerArgumentType`).

**Empfehlung:** In 26.4-Zweigen konsequent `StringArgument`/`IntegerArgument` benutzen; `greedyString()`
für Spec-Strings (z. B. `buildbox`).

### 2. Permissions sind ein eigener Typ
`javap net.minecraft.server.permissions.PermissionProviderCheck` / `PermissionCheck$Require`:

```
PermissionProviderCheck(PermissionCheck) implements Predicate<PermissionSetSupplier>
PermissionCheck.Require(Permission)  // record, prüft ein Permission
```

Rohe Lambdas (`.requires(src -> src.permissions().hasPermission(...))`) werden abgelehnt
(`UnsupportedOperationException: Unsupported predicate … use vanilla's PermissionProviderCheck or
fabric's PermissionPredicates`).

**Empfehlung:**
`.requires(new PermissionProviderCheck<CommandSourceStack>(new PermissionCheck.Require(Permissions.COMMANDS_ADMIN)))`.
`CommandSourceStack implements PermissionSetSupplier`, passt also direkt.

### 3. `CommonListenerCookie` hat ein fünftes Feld
`javap net.minecraft.server.network.CommonListenerCookie` (26.4): Konstruktor
`(GameProfile, int, ClientInformation, boolean, ClientDebugInfo)`. Der bisherige Vier-Argument-Aufruf
in `BotManager` kompiliert nicht mehr; `null` für `ClientDebugInfo` ist zulässig (getestet, Bot spawnt).

## Nicht gefunden / offen
- Ob `ClientDebugInfo` in Zukunft Pflichtdaten braucht (z. B. Marken-Strings) — derzeit `null` ok.
- Ob ViaFabric 26.4 unterstützt: nein (Stand 2026-12-09, 0.4.22 erlaubt ≤26.3). Deshalb ist der
  Via-Stack beim 26.4-Deploy deaktiviert (`mods-disabled/`).

## Konsequenz für den Prozess
Der Preflight (`scripts/mc_preflight.py`) prüft jetzt Mod- und Server-Version **vor** dem Neustart;
`scripts/deploy_mc.py` rollt bei Fehlstart automatisch zurück. Beides entstand aus genau diesen drei
Brüchen.
