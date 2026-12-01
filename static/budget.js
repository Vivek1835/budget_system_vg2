// budget.js - shows what the budget means while the user types.
// This script calculates a daily estimate and the 80 percent warning threshold.

var limitBox = document.getElementById("limit");
// The preview element receives the calculated budget explanation.
var preview = document.getElementById("preview");


// Turns 12000 into "12 000 kr"
function formatMoney(number) {
  // Round and format the number as a displayed kroner amount.
  var text = String(Math.round(number));
  var result = "";
  var count = 0;

  for (var i = text.length - 1; i >= 0; i--) {
    result = text.charAt(i) + result;
    count = count + 1;

    if (count % 3 === 0 && i > 0) {
      result = " " + result;
    }
  }

  return result + " kr";
}


function updatePreview() {
  // Convert the input text to a numeric budget limit.
  var limit = Number(limitBox.value);

  // Clear the preview if the entered limit is not positive.
  if (limit <= 0) {
    preview.textContent = "";
    return;
  }

  // Treat a 30-day month and 80 percent usage as the preview assumptions.
  var warningAt = limit * 0.8;
  var perDay = limit / 30;

  preview.textContent = "That is about " + formatMoney(perDay) + " per day. "
    + "You get a warning when you reach " + formatMoney(warningAt) + ".";
}

limitBox.addEventListener("input", updatePreview);
updatePreview();
