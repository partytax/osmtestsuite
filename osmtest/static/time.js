document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll("time[data-local]").forEach(function (element) {
    const date = new Date(element.dateTime);
    if (!Number.isNaN(date.getTime())) {
      element.title = element.textContent + " UTC";
      element.textContent = date.toLocaleString();
    }
  });
});
