package adris.altoclef;

import adris.altoclef.commands.*;
import adris.altoclef.commands.random.ScanCommand;
import adris.altoclef.commands.random.DummyTaskCommand;
import adris.altoclef.commandsystem.exception.CommandException;

/**
 * Initializes altoclef's built in commands.
 */
public class AltoClefCommands {

    public static void init() throws CommandException {
        // List commands here
        AltoClef.getCommandExecutor().registerNewCommand(
                new HelpCommand(),
                new GetCommand(),
                new ListCommand(),
                new EquipCommand(),
                new DepositCommand(),
                new StashCommand(),
                new GotoCommand(),
                new IdleCommand(),
                new HeroCommand(),
                new CoordsCommand(),
                new StatusCommand(),
                new InventoryCommand(),
                new LocateStructureCommand(),
                new StopCommand(),
                new PauseCommand(),
                new UnPauseCommand(),
                new SetGammaCommand(),
                new TestCommand(),
                new FoodCommand(),
                new MeatCommand(),
                new ReloadSettingsCommand(),
                new GamerCommand(),
                new MarvionCommand(),
                new DummyTaskCommand(),
                new FollowCommand(),
                new BuildCommand(),
                new ScanCommand(),
                new GiveCommand(),
                new TakeCommand(),
                new StoreCommand(),
                new ProtectCommand(),
                new ReplantCommand(),
                new SleepCommand(),
                new WearCommand(),
                new HoldCommand(),
                new TakeOffCommand(),
                new PlaceCommand(),
                new KillCommand(),
                new GotoMobCommand(),
                new JumpCommand(),
                new LookChestCommand(),
                new SortChestCommand(),
                new HarvestCommand(),
                new PlantSeedsCommand(),
                new DigAreaCommand(),
                new ClearStoneCommand(),
                new FillHoleCommand(),
                new BuildWallCommand(),
                new BuildBridgeCommand(),
                new BuildPortalCommand(),
                new UseDoorCommand(),
                new UseLeverCommand(),
                new FindVillageCommand(),
                new ExploreCommand(),
                new BreedCommand(),
                new FeedCommand(),
                new TameCommand(),
                new FishCommand(),
                new TradeCommand(),
                new EnchantCommand(),
                new BrewCommand(),
                new ShootCommand(),
                new ShootMobCommand(),
                new LightCommand()
        );
    }
}
