/* global Stripe */
document.querySelector("button").addEventListener("click", (event) => {
  openMenu(event.target.nextElementSibling);
  Stripe.open(process.env.KEY);
});
