export function warn(message, late) {
  message.style.color = "#b00020"; // BAD
  message.style.padding = "12px"; // BAD
  message.style.setProperty("background", "rgb(255, 0, 0)"); // BAD
  message.style.display = late ? "block" : "none";
  message.style.color = "var(--late)";
  message.classList.add("late");
}
