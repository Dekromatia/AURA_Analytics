const DATA = "./data/";

let alliance, members = [], history = [];
let powerChart, activityChart, historyChart;
let sortField = "power";

const $ = id => document.getElementById(id);
const number = v => Number(v || 0).toLocaleString("ru-RU");
const power = v => (Number(v || 0) / 1e6).toFixed(2) + "M";

async function loadJSON(file) {
  const response = await fetch(DATA + file + "?t=" + Date.now());

  if (!response.ok) throw new Error(file + ": " + response.status);

  return response.json();
}

function makeChart(id, labels, values, label, color) {
  return new Chart($(id), {
    type: "line",
    data: {
      labels,
      datasets: [{
        label,
        data: values,
        borderColor: color,
        backgroundColor: color + "22",
        fill: true,
        tension: 0.3
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      plugins: {
        legend: { labels: { color: "#b8c2d1" } }
      },
      scales: {
        x: {
          ticks: { color: "#8995a8" },
          grid: { color: "#283142" }
        },
        y: {
          ticks: { color: "#8995a8" },
          grid: { color: "#283142" }
        }
      }
    }
  });
}

function renderMembers() {
  const query = $("search").value.toLowerCase();

  const sorted = [...members]
    .filter(m => (m.name || "").toLowerCase().includes(query))
    .sort((a, b) => Number(b[sortField] || 0) - Number(a[sortField] || 0));

  $("memberRows").innerHTML = sorted.map((m, i) => `
    <tr>
      <td>${i + 1}</td>
      <td>${escapeHTML(m.name || "Unknown")}</td>
      <td>${power(m.power)}</td>
      <td>${number(m.kills)}</td>
      <td>${m.active ?? "—"}</td>
      <td>${m.daily_honor ?? "—"}</td>
      <td>${m.daily_tech ?? "—"}</td>
    </tr>
  `).join("");
}

function escapeHTML(value) {
  return String(value).replace(/[&<>"']/g, c => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  })[c]);
}

async function init() {
  try {
    [alliance, history] = await Promise.all([
      loadJSON("alliance.json"),
      loadJSON("history.json")
    ]);

    members = alliance.members || [];

    const a = alliance.alliance || {};

    const totalPower = a.power ??
      members.reduce((sum, m) => sum + Number(m.power || 0), 0);

    const activityValues = members
      .map(m => m.active)
      .filter(v => v !== null && v !== undefined);

    const average = activityValues.length
      ? activityValues.reduce((s, v) => s + Number(v), 0) / activityValues.length
      : 0;

    $("power").textContent = power(totalPower);
    $("count").textContent = number(members.length);
    $("activity").textContent = average.toFixed(1);
    $("kills").textContent = number(
      members.reduce((s, m) => s + Number(m.kills || 0), 0)
    );

    $("freshness").textContent =
      `Возраст снимка Tracker: ${alliance.age_seconds ?? "?"} сек. · ` +
      `Cached: ${alliance.cached ?? "?"} · ` +
      `Refreshing: ${alliance.refreshing ?? "?"}`;

    $("updated").textContent =
      "Сбор: " + new Date(alliance.collected_at).toLocaleString("ru-RU");

    $("status").textContent = "DATA LOADED";
    $("status").classList.add("ok");

    powerChart = makeChart(
      "powerChart",
      ["AURA"],
      [totalPower / 1e6],
      "Power (M)",
      "#d8aa55"
    );

    activityChart = makeChart(
      "activityChart",
      ["Активность", "Нет данных"],
      [
        activityValues.length,
        members.length - activityValues.length
      ],
      "Players",
      "#50b88a"
    );

    const snapshots = history.slice(-168);

    historyChart = makeChart(
      "historyChart",
      snapshots.map(x => new Date(x.timestamp).toLocaleString("ru-RU")),
      snapshots.map(x => Number(x.power || 0) / 1e6),
      "Alliance Power (M)",
      "#d8aa55"
    );

    renderMembers();

  } catch (error) {
    console.error(error);
    $("status").textContent = "DATA ERROR";
    $("status").classList.add("error");
  }
}

document.querySelectorAll("[data-tab]").forEach(button => {
  button.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach(x => x.classList.remove("active"));
    document.querySelectorAll("[data-tab]").forEach(x => x.classList.remove("active"));

    $(button.dataset.tab).classList.add("active");
    button.classList.add("active");
  });
});

document.querySelectorAll("[data-sort]").forEach(button => {
  button.addEventListener("click", () => {
    sortField = button.dataset.sort;
    renderMembers();
  });
});

$("search").addEventListener("input", renderMembers);

init();