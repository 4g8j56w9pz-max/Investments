document.addEventListener("submit", (event) => {
  const form = event.target;
  if (!(form instanceof HTMLFormElement)) {
    return;
  }
  const decision = form.querySelector("select[name='status']");
  if (!decision || decision.value !== "approved_for_manual_execution") {
    return;
  }
  const ok = window.confirm(
    "This records human approval for manual execution only. No trade will be placed."
  );
  if (!ok) {
    event.preventDefault();
  }
});

