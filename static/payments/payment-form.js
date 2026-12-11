/*
 * Interacciones del formulario de pagos.
 *
 * Mejora progresiva: sin JavaScript el formulario sigue funcionando con el
 * campo múltiple y el límite impuesto por el servidor. Este script agrega la
 * búsqueda local del destinatario, la cámara en móviles, la vista previa y el
 * retiro de archivos antes de guardar.
 */
(function () {
  "use strict";

  const form = document.querySelector("[data-payment-form]");
  if (!form) {
    return;
  }

  const fileInput = form.querySelector('input[type="file"][name="evidence_files"]');
  const cameraInput = form.querySelector("#payment-camera");
  const preview = form.querySelector("#payment-evidence-preview");
  const feedback = form.querySelector("#payment-evidence-feedback");
  const maxFiles = parseInt(form.dataset.maxFiles || "10", 10);
  const maxSizeMb = parseInt(form.dataset.maxSizeMb || "15", 10);
  const maxSizeBytes = maxSizeMb * 1024 * 1024;
  const allowedExtensions = ["jpg", "jpeg", "png", "pdf"];
  const objectUrls = new Map();

  function notify(message, kind) {
    if (!feedback) {
      return;
    }
    feedback.textContent = message || "";
    feedback.className = "small mt-2";
    if (kind === "error") {
      feedback.classList.add("text-danger");
    } else if (kind === "success") {
      feedback.classList.add("text-success");
    } else {
      feedback.classList.add("text-muted");
    }
  }

  function currentFiles() {
    if (!fileInput || !fileInput.files) {
      return [];
    }
    return Array.from(fileInput.files);
  }

  function extensionOf(name) {
    const parts = String(name || "").toLowerCase().split(".");
    return parts.length > 1 ? parts.pop() : "";
  }

  function isAllowed(file) {
    return allowedExtensions.includes(extensionOf(file.name));
  }

  function applyFiles(files) {
    if (!fileInput) {
      return;
    }
    const transfer = new DataTransfer();
    files.forEach(function (file) {
      transfer.items.add(file);
    });
    fileInput.files = transfer.files;
    renderPreview();
  }

  function sanitizeFiles(files) {
    const accepted = [];
    let rejected = 0;
    files.forEach(function (file) {
      if (!isAllowed(file) || file.size <= 0 || file.size > maxSizeBytes) {
        rejected += 1;
        return;
      }
      accepted.push(file);
    });
    if (accepted.length > maxFiles) {
      rejected += accepted.length - maxFiles;
      accepted.length = maxFiles;
    }
    if (rejected > 0) {
      notify(
        "Se descartaron " +
          rejected +
          " archivo(s): revisa el formato (JPG, PNG o PDF), el tamaño máximo de " +
          maxSizeMb +
          " MB o el límite de " +
          maxFiles +
          " evidencias.",
        "error"
      );
    } else {
      notify("", "muted");
    }
    return accepted;
  }

  function revokeUrls() {
    objectUrls.forEach(function (url) {
      URL.revokeObjectURL(url);
    });
    objectUrls.clear();
  }

  function buildCard(file, index) {
    const column = document.createElement("div");
    column.className = "col-6 col-md-3";

    const card = document.createElement("div");
    card.className = "border rounded p-2 h-100 d-flex flex-column";

    const isImage = /^image\/(jpeg|png)$/.test(file.type);
    if (isImage) {
      const url = URL.createObjectURL(file);
      objectUrls.set(index, url);
      const image = document.createElement("img");
      image.src = url;
      image.alt = "Vista previa de " + file.name;
      image.className = "img-fluid rounded mb-2";
      image.style.maxHeight = "120px";
      image.style.objectFit = "cover";
      card.appendChild(image);
    } else {
      const icon = document.createElement("div");
      icon.className = "display-6 text-secondary mb-2";
      icon.textContent = "PDF";
      card.appendChild(icon);
    }

    const name = document.createElement("p");
    name.className = "small text-truncate mb-1";
    name.title = file.name;
    name.textContent = file.name;
    card.appendChild(name);

    const size = document.createElement("p");
    size.className = "small text-muted mb-2";
    size.textContent = (file.size / 1024 / 1024).toFixed(2) + " MB";
    card.appendChild(size);

    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "btn btn-outline-danger btn-sm mt-auto";
    remove.textContent = "Quitar";
    remove.addEventListener("click", function () {
      const files = currentFiles();
      files.splice(index, 1);
      applyFiles(files);
    });
    card.appendChild(remove);

    column.appendChild(card);
    return column;
  }

  function renderPreview() {
    if (!preview) {
      return;
    }
    revokeUrls();
    preview.textContent = "";
    const files = currentFiles();
    files.forEach(function (file, index) {
      preview.appendChild(buildCard(file, index));
    });
    if (files.length > 0) {
      notify(
        files.length +
          " evidencia(s) seleccionada(s). Puedes retirarlas o repetir la captura antes de guardar.",
        "muted"
      );
    }
  }

  if (fileInput) {
    fileInput.addEventListener("change", function () {
      applyFiles(sanitizeFiles(currentFiles()));
    });
  }

  if (cameraInput) {
    cameraInput.addEventListener("change", function () {
      const captured = Array.from(cameraInput.files || []);
      cameraInput.value = "";
      if (captured.length === 0) {
        return;
      }
      applyFiles(sanitizeFiles(currentFiles().concat(captured)));
    });
  }

  const search = form.querySelector("#recipient-search");
  const select = form.querySelector("#id_directory_entry");
  const clearSearch = form.querySelector("#recipient-search-clear");
  const searchStatus = form.querySelector("#recipient-search-status");
  if (search && select) {
    // Guarda una copia de todas las opciones para reconstruir la lista. Los
    // navegadores no respetan de forma fiable `option.hidden`, así que el
    // filtrado se resuelve reemplazando el contenido visible del select.
    const recipientGroups = [];
    const emptyOptions = [];
    Array.from(select.children).forEach(function (node) {
      if (node.tagName === "OPTGROUP") {
        recipientGroups.push({
          label: node.label,
          options: Array.from(node.querySelectorAll("option")).map(function (option) {
            return {
              value: option.value,
              label: option.textContent,
              disabled: option.disabled,
            };
          }),
        });
      } else if (node.tagName === "OPTION") {
        emptyOptions.push({
          value: node.value,
          label: node.textContent,
          disabled: node.disabled,
        });
      }
    });

    function appendRecipientOption(parent, optionData, selectedValue) {
      const option = document.createElement("option");
      option.value = optionData.value;
      option.textContent = optionData.label;
      option.disabled = optionData.disabled;
      option.selected = optionData.value === selectedValue;
      parent.appendChild(option);
    }

    function matchingGroups(term, selectedValue) {
      return recipientGroups.map(function (group) {
        return {
          label: group.label,
          options: group.options.filter(function (option) {
            return (
              !term ||
              option.value === selectedValue ||
              option.label.toLowerCase().includes(term)
            );
          }),
        };
      });
    }

    function applyRecipientFilter(rawTerm) {
      const term = rawTerm.trim().toLowerCase();
      const selectedValue = select.value;
      let matches = 0;

      select.textContent = "";
      emptyOptions.forEach(function (optionData) {
        appendRecipientOption(select, optionData, selectedValue);
      });

      matchingGroups(term, selectedValue).forEach(function (group) {
        if (group.options.length === 0) {
          return;
        }
        const groupElement = document.createElement("optgroup");
        groupElement.label = group.label;
        group.options.forEach(function (optionData) {
          appendRecipientOption(groupElement, optionData, selectedValue);
          if (!term || optionData.label.toLowerCase().includes(term)) {
            matches += 1;
          }
        });
        select.appendChild(groupElement);
      });

      // La opción elegida se conserva aunque no coincida con la búsqueda.
      select.value = selectedValue;
      if (clearSearch) {
        clearSearch.hidden = term === "";
      }
      if (searchStatus) {
        if (!term) {
          searchStatus.textContent = "";
        } else if (matches === 0) {
          searchStatus.textContent = selectedValue
            ? "No hay destinatarios que coincidan. Se conserva el seleccionado."
            : "No hay destinatarios que coincidan con la búsqueda.";
        } else {
          searchStatus.textContent =
            matches + " destinatario(s) coinciden con la búsqueda.";
        }
      }
    }

    search.addEventListener("input", function () {
      applyRecipientFilter(search.value);
    });
    search.addEventListener("keydown", function (event) {
      if (event.key === "Enter") {
        // Evita que Enter envíe el formulario de pago.
        event.preventDefault();
        applyRecipientFilter(search.value);
      }
    });
    if (clearSearch) {
      clearSearch.addEventListener("click", function () {
        search.value = "";
        applyRecipientFilter("");
        search.focus();
      });
    }
  }

  const yearInput = form.querySelector("#id_period_year");
  const monthInput = form.querySelector("#id_period_month");
  if (yearInput && monthInput) {
    const todayYear = parseInt(form.dataset.todayYear || "", 10);
    const todayMonth = parseInt(form.dataset.todayMonth || "", 10);

    function clampMonth() {
      const year = parseInt(yearInput.value, 10);
      let maxMonth = 12;
      if (!Number.isNaN(todayYear) && year === todayYear && !Number.isNaN(todayMonth)) {
        maxMonth = todayMonth;
      }
      monthInput.max = String(maxMonth);
      const month = parseInt(monthInput.value, 10);
      if (!Number.isNaN(month) && month > maxMonth) {
        monthInput.value = String(maxMonth);
      }
    }

    yearInput.addEventListener("input", clampMonth);
    yearInput.addEventListener("change", clampMonth);
    clampMonth();
  }
})();
