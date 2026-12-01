import assert from "node:assert/strict";
import test from "node:test";

import { isCurrentSelection } from "../app/static/selection.js";

test("a late response is dropped after another link is selected", () => {
  assert.equal(isCurrentSelection("older", "newer", "older"), false);
});

test("the panel keeps a response for the link that is still selected", () => {
  assert.equal(isCurrentSelection("notes", "notes", "notes"), true);
});

test("a body for a different code is dropped even if the selection matches the request", () => {
  assert.equal(isCurrentSelection("notes", "notes", "other"), false);
});

test("a failed request is still current when the selection has not moved", () => {
  assert.equal(isCurrentSelection("notes", "notes"), true);
});
