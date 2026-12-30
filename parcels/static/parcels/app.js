const timing = performance.getEntriesByType("navigation")[0]?.serverTiming?.find(
  entry => entry.name === "app"
);
if (timing) {
  document.querySelector("#duration").textContent = timing.duration.toLocaleString("uk-UA") + " мс";
  document.querySelector(".timing").hidden = false;
}

document.querySelector("[data-example]")?.addEventListener("click", event => {
  const input = document.querySelector(".search input");
  input.value = event.currentTarget.textContent;
  input.focus();
});

const toast = document.querySelector("#toast");
let hideToast;
for (const button of document.querySelectorAll("[data-copy]")) {
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(button.dataset.copy);
      toast.textContent = "Трек-номер скопійовано";
    } catch {
      toast.textContent = "Не вдалося скопіювати номер";
    }
    clearTimeout(hideToast);
    hideToast = setTimeout(() => { toast.textContent = ""; }, 2200);
  });
}
