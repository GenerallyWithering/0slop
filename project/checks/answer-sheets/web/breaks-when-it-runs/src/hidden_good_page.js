function openMenu(menu) {
  menu.hidden = false;
  menu.dispatchEvent(new CustomEvent("open"));
}
