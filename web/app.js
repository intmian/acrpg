const runButton = document.querySelector("#run");
const randomizeButton = document.querySelector("#randomize");
const seedInput = document.querySelector("#seed");
const playerCountInput = document.querySelector("#player-count");
const modelInput = document.querySelector("#model");
const thinkingInput = document.querySelector("#thinking");
const playersEl = document.querySelector("#players");
const summaryEl = document.querySelector("#summary");
const battleEl = document.querySelector("#battle");
const speechEl = document.querySelector("#speech");
const thoughtsEl = document.querySelector("#thoughts");

playerCountInput.addEventListener("change", () => renderPlayers(Number(playerCountInput.value)));
randomizeButton.addEventListener("click", randomizeLevels);

runButton.addEventListener("click", async () => {
  runButton.disabled = true;
  renderSummary({ Status: "Running" });
  battleEl.replaceChildren();
  speechEl.replaceChildren();
  thoughtsEl.replaceChildren();
  try {
    const params = new URLSearchParams({
      seed: seedInput.value,
      players: playerCountInput.value,
      levels: currentLevels().join(","),
      model: modelInput.value,
      thinking: thinkingInput.value
    });
    const response = await fetch(`/api/smoke?${params.toString()}`);
    const summary = await response.json();
    renderSummary({
      Status: "Finished",
      Winner: summary.winner,
      Session: summary.session_id,
      Decisions: summary.decision_count,
      Events: summary.event_count
    });
    renderBattle(summary.result);
    renderSpeech(summary.result.chat_log);
    renderThoughts(summary.observer_log);
  } catch (error) {
    renderSummary({ Status: "Error", Message: String(error) });
  } finally {
    runButton.disabled = false;
  }
});

function renderPlayers(count) {
  playersEl.replaceChildren();
  for (let index = 1; index <= count; index += 1) {
    const row = document.createElement("div");
    row.className = "player-row";

    const name = document.createElement("strong");
    name.textContent = `P${index}`;

    const level = document.createElement("select");
    level.dataset.playerLevel = String(index);
    for (let value = 1; value <= 5; value += 1) {
      const option = document.createElement("option");
      option.value = String(value);
      option.textContent = `Level ${value}`;
      if (value === 3) option.selected = true;
      level.append(option);
    }

    row.append(name, level);
    playersEl.append(row);
  }
}

function randomizeLevels() {
  for (const select of playersEl.querySelectorAll("select")) {
    select.value = String(Math.floor(Math.random() * 5) + 1);
  }
}

function currentLevels() {
  return Array.from(playersEl.querySelectorAll("select"), (select) => Number(select.value));
}

function renderSummary(items) {
  summaryEl.replaceChildren();
  for (const [label, value] of Object.entries(items)) {
    const dt = document.createElement("dt");
    dt.textContent = label;
    const dd = document.createElement("dd");
    dd.textContent = value;
    summaryEl.append(dt, dd);
  }
}

function renderBattle(result) {
  const lines = [
    ["Result", result.reason],
    ["Score", `blue ${result.score.blue}, red ${result.score.red}`],
    ["Quests", result.quest_history.map(formatQuest).join(" / ")],
    ["Votes", result.vote_history.map(formatVote).join(" / ")]
  ];
  battleEl.replaceChildren(...lines.map(([label, value]) => {
    const row = document.createElement("div");
    row.className = "battle-line";
    const key = document.createElement("span");
    key.textContent = label;
    const text = document.createElement("span");
    text.textContent = value;
    row.append(key, text);
    return row;
  }));
}

function renderSpeech(chatLog) {
  const items = chatLog
    .filter((entry) => entry.message)
    .slice(-24)
    .map((entry) => `${entry.player}: ${entry.message}`);
  speechEl.replaceChildren(...items.map(renderListItem));
}

function renderThoughts(observerLog) {
  const items = observerLog.slice(-32).map((entry) => {
    const item = document.createElement("li");
    const box = document.createElement("div");
    box.className = "thought-item";
    const title = document.createElement("strong");
    title.textContent = `${entry.player} · ${entry.action}`;
    const publicLine = document.createElement("em");
    publicLine.textContent = entry.public_message ? `Public: ${entry.public_message}` : "Public: silent";
    const thought = document.createElement("p");
    thought.textContent = entry.internal_thoughts || "No private thought recorded.";
    box.append(title, publicLine, thought);
    item.append(box);
    return item;
  });
  thoughtsEl.replaceChildren(...items);
}

function renderListItem(text) {
  const item = document.createElement("li");
  item.textContent = text;
  return item;
}

function formatQuest(quest) {
  const result = quest.success ? "success" : "fail";
  return `Q${quest.round} ${result} (${quest.fail_count} fail)`;
}

function formatVote(vote) {
  return `R${vote.round}.${vote.attempt} ${vote.approve_count}-${vote.reject_count}`;
}

renderPlayers(Number(playerCountInput.value));
