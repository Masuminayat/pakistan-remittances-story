/* With scripts disabled, all diagrams and the complete directory remain readable. */
"use strict";

const routes = [...document.querySelectorAll("#routes article")];
const choices = document.getElementById("choices");
function selectRoute(index) {
  routes.forEach((route, i) => {
    route.hidden = i !== index;
    choices.children[i].setAttribute("aria-pressed", i === index);
  });
}
routes.forEach((route, index) => {
  const title = route.querySelector("h3");
  const button = document.createElement("button");
  button.textContent = title.textContent;
  title.hidden = true;
  button.addEventListener("click", () => selectRoute(index));
  choices.append(button);
});
selectRoute(0);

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

// A source may link to a file hidden by an earlier search.
document.querySelectorAll(".outputs a").forEach(link => {
  link.addEventListener("click", () => {
    find.value = "";
    filterFiles();
  });
});
function openExample() {
  if (location.hash === "#example") document.getElementById("example").open = true;
}
window.addEventListener("hashchange", openExample);
openExample();
