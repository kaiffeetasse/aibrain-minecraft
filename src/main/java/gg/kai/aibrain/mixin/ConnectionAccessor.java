package gg.kai.aibrain.mixin;

import io.netty.channel.Channel;
import net.minecraft.network.Connection;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

/**
 * Carpet-style access to the private Netty channel of a Connection. A fake
 * player has no socket, so we install an EmbeddedChannel to make the connection
 * look open (ender pearls, chunk tracking, and disconnect handling rely on it).
 */
@Mixin(Connection.class)
public interface ConnectionAccessor {
	@Accessor("channel")
	void aibrain$setChannel(Channel channel);
}
