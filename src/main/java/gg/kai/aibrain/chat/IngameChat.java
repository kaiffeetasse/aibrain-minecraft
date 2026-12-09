package gg.kai.aibrain.chat;

import java.util.Locale;

import net.fabricmc.fabric.api.message.v1.ServerMessageEvents;
import net.minecraft.network.chat.ChatType;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.PlayerChatMessage;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;

import gg.kai.aibrain.agent.AgentController;
import gg.kai.aibrain.bot.BotManager;

/**
 * Chat-Brücke: ein Satz im normalen Minecraft-Chat startet eine Agenten-Aufgabe.
 *
 * <p>Zwei Formen, beide ohne Slash (damit es sich wie Reden anfühlt):
 * <pre>
 *   AIBrain hole 5 Eichenholz
 *   !ai hole 5 Eichenholz
 * </pre>
 *
 * <p>Der Bot antwortet im Chat, statt still zu bleiben: „Alles klar …" bzw.
 * „Ich arbeite noch an …". Alles andere im Chat wird ignoriert — der Listener
 * darf den Server nicht mitdenken lassen, was Menschen zueinander sagen.
 */
public final class IngameChat {
	/** Höchstlänge einer Chat-Aufgabe; längere Sätze werden abgeschnitten. */
	static final int MAX_TASK = 300;

	private IngameChat() {
	}

	public static void register() {
		ServerMessageEvents.CHAT_MESSAGE.register(IngameChat::onChat);
	}

	static void onChat(PlayerChatMessage message, ServerPlayer sender, ChatType.Bound bound) {
		ServerPlayer bot = BotManager.getBot();
		if (bot == null || bot == sender) return;
		String raw = message.signedContent();
		if (raw == null) return;
		String task = taskFrom(raw, BotManager.getBotName());
		if (task == null) return;

		String who = sender.getName().getString();
		if (AgentController.isBusy()) {
			say(bot, who + ", ich arbeite noch: " + AgentController.status());
			return;
		}
		boolean started = AgentController.submit(task, "chat");
		if (started) {
			say(bot, "Alles klar, " + who + " — ich kümmere mich: " + task);
		} else {
			say(bot, who + ", das konnte ich nicht starten.");
		}
	}

	/**
	 * Erkennt die Aufgab form und gibt den reinen Auftrag zurück, sonst null.
	 * Getrennt von {@link #onChat}, damit die Erkennung ohne Server testbar ist.
	 */
	static String taskFrom(String raw, String botName) {
		if (raw == null || botName == null || botName.isBlank()) return null;
		String text = raw.strip();
		if (text.isEmpty()) return null;

		String task = null;
		String lower = text.toLowerCase(Locale.ROOT);
		String bot = botName.toLowerCase(Locale.ROOT);
		if (lower.startsWith(bot)) {
			String rest = text.substring(bot.length());
			// Wortgrenze: "AIBrainer" ist kein Aufruf, "AIBrain: mach X" schon.
			boolean boundary = rest.isEmpty() || rest.startsWith(":") || rest.startsWith(",")
				|| Character.isWhitespace(rest.charAt(0));
			if (boundary) task = rest;
		} else if (lower.startsWith("!ai ")) {
			task = text.substring(4);
		} else if (lower.startsWith("!aibrain ")) {
			task = text.substring(9);
		}
		if (task == null) return null;
		// "AIBrain: mach X" und "AIBrain mach X" sollen beide funktionieren.
		task = task.replaceFirst("^[:,]?\\s*", "").strip();
		if (task.isEmpty()) return null;
		return task.length() > MAX_TASK ? task.substring(0, MAX_TASK) : task;
	}

	/** Antwort als echter Chat des Bots, nicht als Systemzeile. */
	static void say(ServerPlayer bot, String text) {
		MinecraftServer server = bot.level().getServer();
		if (server == null) return;
		PlayerChatMessage reply = PlayerChatMessage.unsigned(bot.getUUID(), text);
		server.getPlayerList().broadcastChatMessage(reply, bot, ChatType.bind(ChatType.CHAT, bot));
	}

	/** Nur für Tests/Diagnose: die erkannte Form als Text. */
	public static String describePrefix() {
		return "AIBrain <Auftrag> oder !ai <Auftrag>";
	}
}
