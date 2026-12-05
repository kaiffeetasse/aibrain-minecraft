package gg.kai.aibrain.bot;

import io.netty.channel.ChannelFutureListener;
import io.netty.channel.embedded.EmbeddedChannel;
import net.minecraft.network.Connection;
import net.minecraft.network.PacketListener;
import net.minecraft.network.ProtocolInfo;
import net.minecraft.network.protocol.Packet;
import net.minecraft.network.protocol.PacketFlow;

import gg.kai.aibrain.mixin.ConnectionAccessor;

/**
 * A Connection without a socket. All outbound packets are discarded; the
 * EmbeddedChannel only provides a live channel object for vanilla bookkeeping.
 */
public final class FakeConnection extends Connection {
	public FakeConnection() {
		super(PacketFlow.SERVERBOUND);
		((ConnectionAccessor) (Object) this).aibrain$setChannel(new EmbeddedChannel());
	}

	@Override
	public void setReadOnly() {
		// no socket, nothing to do
	}

	@Override
	public void send(Packet<?> packet, ChannelFutureListener listener, boolean flush) {
		// no client to send to
	}

	@Override
	public void handleDisconnection() {
		// the fake player is removed explicitly by BotManager
	}

	@Override
	public void setListenerForServerboundHandshake(PacketListener listener) {
		// no handshake
	}

	@Override
	public <T extends PacketListener> void setupInboundProtocol(ProtocolInfo<T> protocol, T listener) {
		// no inbound protocol
	}
}
