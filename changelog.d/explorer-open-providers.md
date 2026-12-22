- **The explorer takes an API key from more providers, and from any OpenAI-compatible service (site; no schema change).**
  The key menu adds Google Gemini and Mistral, and *Other*: a service's address, for a university's own (Virginia Tech
  ARC's is suggested) or a model on the reader's computer. Each address has its own key and its own approval for a
  private graph; only https, or this computer. A run stops if the key in use changes while it is running.
- **A curation in the explorer ends only when the model says it is done, and never as an empty graph (site).** A model
  that stopped early, or ran out of room while thinking, was taken as finished, and a graph with only the source's
  record was added. It is now asked to go on, up to three times in a row, and a curation that recorded nothing fails
  and says why. Services added by address stream their replies, so a long one is not refused.
- **The explorer says what a model needs, and what to do when it is not enough (site).** The key menu and Curate a source
  ask for a large context window and tool calling, and warn for models known to be too small. A curation that failed
  because of its model says why, names a better one where it knows it, and offers *Change the model*.
