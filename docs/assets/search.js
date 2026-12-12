const query = document.querySelector("#q");
const results = document.querySelector("#results");
const count = document.querySelector("#count");
const directory = document.querySelector("#all-directory");
const year = document.querySelector("#search-year");
const volume = document.querySelector("#search-volume");
const clear = document.querySelector("#clear-search");
const cards = [...(directory || results).querySelectorAll("[data-search]")];
const entries = cards.map(card => ({
    card: directory ? card.cloneNode(true) : card,
    text: card.dataset.search.toLowerCase(),
    year: card.dataset.year,
    volume: card.dataset.volume,
}));

function render() {
    const terms = query.value.toLowerCase().trim().split(/\s+/);
    const matches = entries.filter(entry =>
        terms.every(term => entry.text.includes(term)) &&
        (!year?.value || year.value === entry.year) &&
        (!volume?.value || volume.value === entry.volume)
    );
    results.replaceChildren(...matches.map(entry => entry.card));
    count.textContent = matches.length
        ? `${matches.length} of ${entries.length} articles`
        : "No matching articles found.";
}

query.value = new URLSearchParams(location.search).get("q") || "";
query.addEventListener("input", render);
year?.addEventListener("change", render);
volume?.addEventListener("change", render);
clear?.addEventListener("click", () => {
    query.value = "";
    year.value = "";
    volume.value = "";
    render();
    query.focus();
});
render();
