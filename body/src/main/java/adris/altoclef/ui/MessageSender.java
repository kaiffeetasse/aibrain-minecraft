package adris.altoclef.ui;

import adris.altoclef.Debug;
import adris.altoclef.multiversion.entity.PlayerVer;
import gg.kai.body.decide.ChatPace;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.network.ClientPlayNetworkHandler;

import java.util.Comparator;
import java.util.PriorityQueue;

/**
 * We can't send messages immediately as the server will kick us.
 * As such, we will send messages in a delayed queued fashion.
 */
public class MessageSender {

    private final PriorityQueue<BaseMessage> whisperQueue = new PriorityQueue<>(
            Comparator.comparingInt((BaseMessage msg) -> msg.priority.getImportance())
                    .thenComparingInt(msg -> msg.index)
    );
    //private final Queue<Whisper> _whisperQueue = new ArrayDeque<>();

    private final ChatPace pace = new ChatPace();

    private int messageCounter = 0;

    public void tick() {
        pace.tick();
        if (canSendMessage()) {
            if (!whisperQueue.isEmpty()) {
                BaseMessage msg = whisperQueue.poll();
                assert msg != null;
                sendChatInstant(msg.getChatInput(), msg instanceof Whisper);
                pace.sent();
            }
        }
    }

    public void enqueueWhisper(String username, String message, MessagePriority priority) {
        whisperQueue.add(new Whisper(username, message, priority, messageCounter++));
    }

    public void enqueueChat(String message, MessagePriority priority) {
        whisperQueue.add(new ChatMessage(message, priority, messageCounter++));
    }

    private boolean canSendMessage() {
        return pace.maySend();
    }

    private void sendChatInstant(String message, boolean command) {
        if (MinecraftClient.getInstance().player == null) {
            Debug.logError("Failed to send chat message as no client loaded.");
            return;
        }

        ClientPlayNetworkHandler networkHandler =  MinecraftClient.getInstance().getNetworkHandler();
        assert networkHandler != null;

        if (command) {
            PlayerVer.sendChatCommand(MinecraftClient.getInstance().player, message);
        } else {
            PlayerVer.sendChatMessage(MinecraftClient.getInstance().player, message);
        }
    }

    private static abstract class BaseMessage {
        public MessagePriority priority;
        public int index;

        public BaseMessage(MessagePriority priority, int index) {
            this.priority = priority;
            this.index = index;
        }

        public abstract String getChatInput();
    }

    private static class Whisper extends BaseMessage {
        public String username;
        public String message;

        public Whisper(String username, String message, MessagePriority priority, int index) {
            super(priority, index);
            this.username = username;
            this.message = message;
        }

        @Override
        public String getChatInput() {
            return "msg " + username + " " + message;
        }
    }

    private static class ChatMessage extends BaseMessage {

        public String message;

        public ChatMessage(String message, MessagePriority priority, int index) {
            super(priority, index);
            this.message = message;

        }

        @Override
        public String getChatInput() {
            return message;
        }
    }
}
