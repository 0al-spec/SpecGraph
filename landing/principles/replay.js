const replay = document.querySelector(".drawing > .replay");
let artwork = document.querySelector(".drawing > svg");

if (replay && artwork) {
  replay.addEventListener("click", () => {
    // A fresh SVG restarts all staggered CSS timelines together, even mid-play.
    const next = artwork.cloneNode(true);
    artwork.replaceWith(next);
    artwork = next;
  });
  replay.hidden = false;
}
