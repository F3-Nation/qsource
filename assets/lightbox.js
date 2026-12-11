// Click (or tap, or Enter) a picture in the text to see it full size.
// Pictures that are already links (to another page or a shop) are left alone.
(function () {
  var imgs = document.querySelectorAll(".essay img, .study img, .intro img, .qpoint img, .kit-imgs img");
  if (!imgs.length) return;
  var dlg = document.createElement("dialog");
  dlg.className = "lightbox";
  dlg.innerHTML = '<button type="button" class="lightbox-close" aria-label="Close">&times;</button><img alt="">';
  document.body.appendChild(dlg);
  var big = dlg.querySelector("img");
  function open(img) {
    big.src = img.currentSrc || img.src;
    big.alt = img.alt;
    dlg.showModal();
  }
  // Any click closes it: on the picture, the backdrop or the close button.
  dlg.addEventListener("click", function () { dlg.close(); });
  dlg.addEventListener("close", function () { big.removeAttribute("src"); });
  imgs.forEach(function (img) {
    if (img.closest("a")) return;
    img.classList.add("zoomable");
    img.tabIndex = 0;
    img.setAttribute("role", "button");
    img.setAttribute("aria-label", (img.alt ? img.alt + ": " : "") + "show larger");
    img.addEventListener("click", function () { open(img); });
    img.addEventListener("keydown", function (e) {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(img); }
    });
  });
})();
