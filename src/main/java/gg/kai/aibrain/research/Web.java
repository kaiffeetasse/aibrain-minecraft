package gg.kai.aibrain.research;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.HexFormat;
import java.util.Locale;
import java.util.concurrent.CompletableFuture;

import gg.kai.aibrain.AIBrainMod;
import gg.kai.aibrain.config.AIBrainConfig;

/**
 * HTTP research with an allowlist, size limit, timeout and on-disk cache.
 * Fetched text is data for the model, never instructions: the system prompt
 * says so explicitly, and the tool wraps every result in a plain JSON field.
 */
public final class Web {
	private static final HttpClient CLIENT = HttpClient.newBuilder()
		.followRedirects(HttpClient.Redirect.NORMAL)
		.connectTimeout(Duration.ofSeconds(10))
		.build();

	private Web() {
	}

	public static CompletableFuture<String> fetch(String url) {
		return CompletableFuture.supplyAsync(() -> {
			try {
				if (!allowed(url)) {
					return error("domain not in the research allowlist: " + host(url));
				}
				Path cached = cachePath(url);
				if (cached != null && Files.exists(cached)) {
					String body = Files.readString(cached, StandardCharsets.UTF_8);
					if (System.currentTimeMillis() - Files.getLastModifiedTime(cached).toMillis() < 3_600_000L) {
						return body;
					}
				}
				HttpRequest.Builder builder = HttpRequest.newBuilder(URI.create(url))
					.header("User-Agent", "AIBrain/0.1 (Minecraft research agent)")
					.timeout(Duration.ofSeconds(AIBrainConfig.researchTimeoutSeconds()))
					.GET();
				String token = System.getenv("GITHUB_TOKEN");
				if (token != null && !token.isBlank() && host(url).contains("github")) {
					builder.header("Authorization", "Bearer " + token);
				}
				HttpResponse<String> response = CLIENT.send(builder.build(), HttpResponse.BodyHandlers.ofString());
				if (response.statusCode() >= 400) {
					return error("HTTP " + response.statusCode() + " for " + url);
				}
				String text = text(response.body(), AIBrainConfig.researchMaxBytes());
				if (cached != null) {
					Files.createDirectories(cached.getParent());
					Files.writeString(cached, text, StandardCharsets.UTF_8);
				}
				return text;
			} catch (IOException | InterruptedException exception) {
				Thread.currentThread().interrupt();
				return error(exception.getClass().getSimpleName() + ": " + exception.getMessage());
			} catch (Exception exception) {
				return error(exception.getClass().getSimpleName() + ": " + exception.getMessage());
			}
		});
	}

	public static CompletableFuture<String> search(String query) {
		String searx = AIBrainConfig.researchSearxngUrl();
		if (!searx.isBlank()) {
			String url = searx.replaceAll("/+$", "") + "/search?q=" + encode(query) + "&format=json";
			return fetch(url);
		}
		return fetch("https://html.duckduckgo.com/html/?q=" + encode(query));
	}

	public static CompletableFuture<String> githubFile(String repo, String path, String ref) {
		String cleanRepo = repo.replaceAll("^https?://github.com/", "").replaceAll("\\.git$", "").replaceAll("/+$", "");
		String branch = ref == null || ref.isBlank() ? "main" : ref;
		return fetch("https://raw.githubusercontent.com/" + cleanRepo + "/" + branch + "/" + path);
	}

	/** Strips scripts, styles and tags so the model gets readable text. */
	public static String text(String html, int maxBytes) {
		if (html == null) {
			return "";
		}
		String text = html
			.replaceAll("(?is)<script.*?</script>", " ")
			.replaceAll("(?is)<style.*?</style>", " ")
			.replaceAll("(?is)<noscript.*?</noscript>", " ")
			.replaceAll("(?is)<!--.*?-->", " ")
			.replaceAll("(?s)<[^>]+>", " ")
			.replace("&nbsp;", " ")
			.replace("&amp;", "&")
			.replace("&lt;", "<")
			.replace("&gt;", ">")
			.replace("&quot;", "\"")
			.replace("&#39;", "'")
			.replaceAll("[ \\t\\x0B\\f\\r]+", " ")
			.replaceAll("\\n\\s*\\n+", "\n");
		if (text.length() > maxBytes) {
			text = text.substring(0, maxBytes);
		}
		return text.trim();
	}

	private static boolean allowed(String url) {
		String host = host(url);
		if (host.isBlank() || host.equals("localhost") || host.matches("^\\d+\\.\\d+\\.\\d+\\.\\d+$")) {
			return false;
		}
		String allow = AIBrainConfig.researchAllowDomains();
		if (allow.isBlank()) {
			return true;
		}
		for (String domain : allow.split(",")) {
			String trimmed = domain.trim().toLowerCase(Locale.ROOT);
			if (!trimmed.isEmpty() && (host.equals(trimmed) || host.endsWith("." + trimmed))) {
				return true;
			}
		}
		return false;
	}

	public static String host(String url) {
		try {
			return URI.create(url).getHost() == null ? "" : URI.create(url).getHost().toLowerCase(Locale.ROOT);
		} catch (Exception exception) {
			return "";
		}
	}

	private static Path cachePath(String url) {
		try {
			MessageDigest digest = MessageDigest.getInstance("SHA-1");
			String hash = HexFormat.of().formatHex(digest.digest(url.getBytes(StandardCharsets.UTF_8)));
			return AIBrainConfig.getDataDirectory().resolve("cache").resolve(hash + ".txt");
		} catch (Exception exception) {
			return null;
		}
	}

	private static String encode(String value) {
		return java.net.URLEncoder.encode(value, StandardCharsets.UTF_8);
	}

	private static String error(String message) {
		AIBrainMod.LOGGER.warn("Research error: {}", message);
		return "ERROR: " + message;
	}
}
