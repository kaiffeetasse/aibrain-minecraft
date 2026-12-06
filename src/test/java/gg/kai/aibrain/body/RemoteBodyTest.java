package gg.kai.aibrain.body;

import com.google.gson.JsonObject;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import net.minecraft.core.BlockPos;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicInteger;

import gg.kai.aibrain.agent.ToolCallResult;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class RemoteBodyTest {
	private HttpServer server;
	private final List<String> requests = new CopyOnWriteArrayList<>();
	private final AtomicInteger statePolls = new AtomicInteger();
	/** Details the stub /state hands out in order; the last one repeats. */
	private volatile List<String> details = List.of("idle");
	/** When set, /state answers with this body instead of a detail. */
	private volatile String rawState;
	private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(2)).build();

	@BeforeEach
	void start() throws IOException {
		server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
		server.createContext("/state", exchange -> {
			requests.add(exchange.getRequestURI().toString());
			int index = Math.min(statePolls.getAndIncrement(), details.size() - 1);
			if (rawState != null) {
				respond(exchange, rawState);
				return;
			}
			respond(exchange, "{\"inGame\":true,\"name\":\"Bot\",\"pos\":[1.5,64.0,2.5],\"path\":0,\"detail\":\""
				+ details.get(index) + "\"}");
		});
		for (String path : List.of("/goto", "/mine", "/place", "/stop")) {
			server.createContext(path, exchange -> {
				requests.add(exchange.getRequestURI().toString());
				respond(exchange, "{\"ok\":true}");
			});
		}
		server.start();
	}

	@AfterEach
	void stop() {
		server.stop(0);
	}

	private String baseUrl() {
		return "http://127.0.0.1:" + server.getAddress().getPort();
	}

	private static void respond(HttpExchange exchange, String body) throws IOException {
		byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
		exchange.getResponseHeaders().add("content-type", "application/json");
		exchange.sendResponseHeaders(200, bytes.length);
		try (OutputStream out = exchange.getResponseBody()) {
			out.write(bytes);
		}
	}

	/** Simulates server ticks; waits for each tick's request so the run does not depend on timing. */
	private static int run(RemoteActionTask task, int maxTicks) {
		int ticks = 0;
		while (!task.isDone() && ticks < maxTicks) {
			task.poll();
			task.awaitInflight(2000);
			ticks++;
		}
		return ticks;
	}

	@Test
	void stateAddsBodyField() {
		details = List.of("idle");
		JsonObject state = new RemoteBody(baseUrl(), http).state(null);
		assertEquals("remote", state.get("body").getAsString());
		assertEquals("Bot", state.get("name").getAsString());
		assertEquals("idle", state.get("detail").getAsString());
	}

	@Test
	void moveSendsGotoAndCompletesOnArrived() {
		details = List.of("goto 10,64,-3", "path 3/9", "arrived at 10,64,-3");
		ToolCallResult result = new RemoteBody(baseUrl(), http).moveTo(null, new BlockPos(10, 64, -3));
		assertFalse(result.isImmediate());
		RemoteActionTask task = (RemoteActionTask) result.task();
		int ticks = run(task, 30);
		assertTrue(task.isDone(), "task not done after " + ticks + " ticks: " + task.status());
		assertFalse(task.isFailed(), task.resultJson());
		assertTrue(requests.contains("/goto?x=10&y=64&z=-3"), requests.toString());
		JsonObject json = com.google.gson.JsonParser.parseString(task.resultJson()).getAsJsonObject();
		assertTrue(json.get("ok").getAsBoolean());
		assertEquals("arrived at 10,64,-3", json.get("detail").getAsString());
	}

	@Test
	void noPathFailsTask() {
		details = List.of("no path to 10,64,-3");
		RemoteActionTask task = (RemoteActionTask) new RemoteBody(baseUrl(), http)
			.moveTo(null, new BlockPos(10, 64, -3)).task();
		run(task, 30);
		assertTrue(task.isDone());
		assertTrue(task.isFailed());
		assertTrue(task.resultJson().contains("no path"), task.resultJson());
	}

	/** The /stop is fire-and-forget, so wait for it to reach the stub. */
	private boolean stopReceived() throws InterruptedException {
		for (int i = 0; i < 100 && !requests.contains("/stop"); i++) {
			Thread.sleep(20);
		}
		return requests.contains("/stop");
	}

	@Test
	void malformedStateFailsTask() {
		rawState = "{\"inGame\":true,\"detail\":{}}";
		RemoteActionTask task = (RemoteActionTask) new RemoteBody(baseUrl(), http)
			.moveTo(null, new BlockPos(10, 64, -3)).task();
		run(task, 30);
		assertTrue(task.isDone());
		assertTrue(task.isFailed());
		assertTrue(task.resultJson().contains("malformed connector answer"), task.resultJson());
	}

	@Test
	void failureAfterAckSendsStop() throws InterruptedException {
		details = List.of("dig timeout at 10,63,-3");
		RemoteActionTask task = (RemoteActionTask) new RemoteBody(baseUrl(), http)
			.moveTo(null, new BlockPos(10, 64, -3)).task();
		run(task, 30);
		assertTrue(task.isFailed());
		assertTrue(stopReceived(), requests.toString());
	}

	@Test
	void cancelAfterAckSendsStop() throws InterruptedException {
		details = List.of("path 3/9");
		RemoteActionTask task = (RemoteActionTask) new RemoteBody(baseUrl(), http)
			.moveTo(null, new BlockPos(10, 64, -3)).task();
		run(task, 5);
		assertFalse(task.isDone());
		task.cancel(null);
		assertTrue(task.isDone());
		assertTrue(stopReceived(), requests.toString());
	}

	@Test
	void connectionRefusedFails() throws IOException {
		int unused;
		try (ServerSocket socket = new ServerSocket(0)) {
			unused = socket.getLocalPort();
		}
		RemoteActionTask task = (RemoteActionTask) new RemoteBody("http://127.0.0.1:" + unused, http)
			.moveTo(null, new BlockPos(1, 2, 3)).task();
		run(task, 30);
		assertTrue(task.isDone());
		assertTrue(task.isFailed());
		assertNotNull(task.resultJson());
		assertTrue(task.resultJson().contains("connector"), task.resultJson());
	}
}
