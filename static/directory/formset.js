(function () {
  "use strict";

  document.addEventListener("click", function (event) {
    var addButton = event.target.closest("[data-formset-add]");
    if (addButton) {
      event.preventDefault();
      addRow(addButton.getAttribute("data-formset-add"));
      return;
    }

    var removeButton = event.target.closest("[data-formset-remove]");
    if (removeButton) {
      event.preventDefault();
      removeRow(removeButton);
    }
  });

  function addRow(prefix) {
    var totalInput = document.querySelector('input[name="' + prefix + '-TOTAL_FORMS"]');
    var body = document.querySelector('[data-formset-body="' + prefix + '"]');
    var template = document.querySelector('template[data-formset-template="' + prefix + '"]');
    if (!totalInput || !body || !template || !template.content.firstElementChild) {
      return;
    }

    var index = parseInt(totalInput.value, 10);
    if (Number.isNaN(index)) {
      index = 0;
    }

    var row = template.content.firstElementChild.cloneNode(true);
    row.innerHTML = row.innerHTML.replace(/__prefix__/g, String(index));
    body.appendChild(row);
    totalInput.value = String(index + 1);
  }

  function removeRow(button) {
    var row = button.closest("[data-formset-row]");
    if (!row) {
      return;
    }
    var checkbox = row.querySelector('input[type="checkbox"][name$="-DELETE"]');
    if (checkbox) {
      checkbox.checked = true;
    }
    row.style.display = "none";
  }
})();
