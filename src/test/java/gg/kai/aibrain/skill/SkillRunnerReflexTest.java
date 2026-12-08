package gg.kai.aibrain.skill;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonObject;
import gg.kai.aibrain.agent.AgentTool;
import gg.kai.aibrain.agent.ToolCallResult;
import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotTask;
import gg.kai.aibrain.bot.TaskManager;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

/**
 * TOK-3: a reflex owns the tick for a moment. A tool call that arrives in that
 * window must be queued, not refused — otherwise a caller waits for a result
 * that never comes (measured 22:16, B7 skill + zombie at the same second).
 */
class SkillRunnerReflexTest {

	private static final AgentTool QUEUED_TOOL = new AgentTool() {
		@Override
		public String name() {
			return "test_skill";
		}

		@Override
		public String description() {
			return "test";
		}

		@Override
		public JsonObject parameters() {
			return new JsonObject();
		}

		@Override
		public ToolCallResult call(AIBrainPlayer bot, JsonObject args) {
			return ToolCallResult.action(new FakeTask());
		}
	};

	@AfterEach
	void cleanUp() {
		TaskManager.clear();
		SkillRunner.resetForTest();
	}

	@Test
	void toolIsQueuedWhileAReflexRuns() {
		TaskManager.preempt(new FakeTask(), "fight");
		assertTrue(TaskManager.inReflex());

		String answer = SkillRunner.start(QUEUED_TOOL, null, new JsonObject());

		assertFalse(answer.contains("busy"), "a reflex must not swallow the tool call: " + answer);
		assertTrue(answer.contains("\"queued\":true"), answer);
	}

	@Test
	void aNormalTaskStillRefusesASecondSkill() {
		TaskManager.installCurrentForTest(new FakeTask());

		String answer = SkillRunner.start(QUEUED_TOOL, null, new JsonObject());

		assertTrue(answer.contains("busy"), answer);
	}

	private static final class FakeTask implements BotTask {
		@Override
		public void tick(AIBrainPlayer bot) {
		}

		@Override
		public boolean isDone() {
			return false;
		}

		@Override
		public String status() {
			return "fake";
		}
	}
}
