# ClarifyPath v1.2.1

## Dependency-map readability fix

- Replaced the low-contrast text on dark dependency nodes with warm-white labels and pale secondary metadata.
- Increased node width and height; requirement labels wrap across up to three lines instead of being truncated to 22 characters.
- Preserved the full requirement statement in each node's SVG title and accessible label.
- Reworked edge anchors for horizontal and vertical relationships.
- Kept a minimum canvas width on smaller screens so nodes remain readable and the graph scrolls horizontally.
- No changes to extraction, status classification, prioritisation, graph relationships, persistence or acceptance-check logic.

## Verification

- `node --check frontend/app.js`
- `python -m pytest -q`
