// dashboard.js - the greeting, the ring and the bars on the Overview page.
// This file initializes the time-based greeting and animates the dashboard visuals.
// It only reads page elements and updates their text or styles.

// ---------- Greeting that depends on the time of day ----------
// Locate the greeting element that is displayed in the dashboard header.

var greeting = document.getElementById("greeting");
// Read the user's name from a data attribute stored on the greeting element.
var name = greeting.getAttribute("data-name");
// Get the current hour in the user's local timezone.
var hour = new Date().getHours();
// Use "Hi" as the default greeting before a more specific time-based word is chosen.
var word = "Hi";

// Choose a greeting based on whether the hour falls in the overnight period.
if (hour < 5) {
  word = "Good night";
// Choose a morning greeting for hours before noon.
} else if (hour < 12) {
  word = "Good morning";
// Choose an afternoon greeting for hours between noon and 6 PM.
} else if (hour < 18) {
  word = "Good afternoon";
// Use the evening greeting for all remaining hours.
} else {
  word = "Good evening";
}

// Combine the chosen greeting word with the user's name and show it on the page.
greeting.textContent = word + ", " + name;


// ---------- The ring fills up slowly ----------
// Locate the ring element whose fill animation is controlled below.

var ring = document.getElementById("ring");
// Convert the ring's target percentage from its data attribute into a number.
var target = Number(ring.getAttribute("data-percent"));
// Read the ring fill color from the element's data attribute.
var color = ring.getAttribute("data-color");
// Track the ring's current animated percentage, starting at zero.
var current = 0;

// Draw the ring using a conic gradient for the requested fill percentage.
function drawRing(percent) {
  // Set the background gradient to the fill color plus the remaining line color.
  ring.style.background = "conic-gradient(" + color + " " + percent + "%, var(--line) 0)";
}

// Render the ring at zero percent before starting the animation.
drawRing(0);

// Repeatedly increase the ring percentage at a short interval.
var timer = setInterval(function () {
  // Increase the displayed percentage by two points per timer update.
  current = current + 2;

  // Stop at the target and clear the interval once the target is reached.
  if (current >= target) {
    current = target;
    clearInterval(timer);
  }

  // Redraw the ring with the latest animated percentage.
  drawRing(current);
}, 15);


// ---------- The category bars grow from 0 ----------
// Find every category bar fill element in the page.

var bars = document.querySelectorAll(".bar-fill");

// Reset all category bar widths to zero before they begin their animation.
for (var i = 0; i < bars.length; i++) {
  bars[i].style.width = "0%";
}

// Wait briefly, then animate each bar to its configured percentage.
setTimeout(function () {
  for (var j = 0; j < bars.length; j++) {
    // Read the target percentage from each bar's data attribute.
    bars[j].style.width = bars[j].getAttribute("data-percent") + "%";
  }
}, 100);
