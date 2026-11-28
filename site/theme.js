try {
  const preference = localStorage.getItem("crickllion.theme");
  if (preference === "light" || preference === "dark") document.documentElement.dataset.theme = preference;
} catch {
  // The stylesheet follows the device theme when browser storage is unavailable.
}
