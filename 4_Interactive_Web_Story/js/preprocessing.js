"use strict";

const find = document.getElementById("find");
const files = [...document.querySelectorAll(".catalogue li")];
function filterFiles() {
  const query = find.value.trim().toLowerCase();
  let matches = 0;
  files.forEach(file => {
    file.hidden = !file.textContent.toLowerCase().includes(query);
    if (!file.hidden) matches++;
  });
  document.querySelectorAll(".catalogue").forEach(group => {
    group.hidden = !group.querySelector("li:not([hidden])");
  });
  document.getElementById("count").textContent = matches
    ? matches + " of " + files.length + " files"
    : "No files found. Try another name or topic.";
}
document.getElementById("search").hidden = false;
find.addEventListener("input", filterFiles);
filterFiles();

// A source link can point to a CSV hidden by a search or a closed list.
function revealTarget(hash = location.hash) {
  const target = document.getElementById(hash.slice(1));
  if (!target) return;
  if (target.matches(".catalogue li")) {
    find.value = "";
    filterFiles();
  }
  const panel = target.closest("details");
  if (panel) {
    panel.open = true;
    target.scrollIntoView({ block: "nearest" });
  }
}
document.querySelectorAll(".outputs a").forEach(link => {
  link.addEventListener("click", () => revealTarget(link.hash));
});
window.addEventListener("hashchange", () => revealTarget());
revealTarget();
