// A detail response may update the panel only while that link is still selected.
// responseCode is omitted when the request failed before a body arrived.

export function isCurrentSelection(requestedCode, selectedCode, responseCode) {
  if (requestedCode !== selectedCode) return false;
  if (responseCode != null && responseCode !== requestedCode) return false;
  return true;
}
