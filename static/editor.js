document.addEventListener("click", e => {
  const box = document.getElementById("plans");
  if (e.target.id === "add-plan" && box && box.children.length < 20) {
    const row = document.createElement("div");
    row.className = "plan-fields";
    row.innerHTML = '<label>Plan name<input required name="label" maxlength="50"></label><label>Price (₹)<input required type="number" min="0" max="1000000" step="0.01" name="price"></label><label>Duration<input required name="duration" maxlength="50"></label><button type="button" class="secondary remove">Remove</button>';
    box.append(row);
  }
  if (e.target.classList.contains("remove") && box && box.children.length > 1) e.target.closest(".plan-fields").remove();
});
