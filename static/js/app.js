(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    var sidebar = document.getElementById("appSidebar");
    if (!sidebar) {
      return;
    }

    function isMobile() {
      return window.matchMedia("(max-width: 991.98px)").matches;
    }

    sidebar.querySelectorAll("a[href]").forEach(function (link) {
      link.addEventListener("click", function () {
        if (!isMobile() || !window.bootstrap) {
          return;
        }
        var instance = window.bootstrap.Offcanvas.getInstance(sidebar);
        if (instance) {
          instance.hide();
        }
      });
    });
  });
})();
