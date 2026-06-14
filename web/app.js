const runButton = document.querySelector("#run");
const seedInput = document.querySelector("#seed");
const summaryEl = document.querySelector("#summary");
const eventsEl = document.querySelector("#events");

runButton.addEventListener("click", async () => {
  runButton.disabled = true;
  renderSummary({ Status: "Running" });
  eventsEl.replaceChildren();
  try {
    const response = await fetch(`/api/smoke?seed=${encodeURIComponent(seedInput.value)}`);
    const summary = await response.json();
    renderSummary({
      Status: "Finished",
      Winner: summary.winner,
      Session: summary.session_id,
      Decisions: summary.decision_count,
      Events: summary.event_count
    });
    renderEvents(summary.result);
  } catch (error) {
    renderSummary({ Status: "Error", Message: String(error) });
  } finally {
    runButton.disabled = false;
  }
});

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

function renderEvents(result) {
  const entries = [
    `Result: ${result.reason}`,
    `Score: blue ${result.score.blue}, red ${result.score.red}`,
    `Quests: ${result.quest_history.length}`,
    `Votes: ${result.vote_history.length}`
  ];
  eventsEl.replaceChildren(...entries.map((text) => {
    const item = document.createElement("li");
    item.textContent = text;
    return item;
  }));
}
