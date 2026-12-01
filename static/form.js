// form.js - the note counter on the Add and Edit pages.
// It updates the displayed character count after each note input change.

var note = document.getElementById("description");
// The note-count element shows how many characters have been entered.
var noteCount = document.getElementById("note-count");

function updateCount() {
  // Copy the input length into the counter text.
  noteCount.textContent = note.value.length;
}

note.addEventListener("input", updateCount);
updateCount();
