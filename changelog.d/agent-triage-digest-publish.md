- **The weekly feedback digest publishes (tools).** `scale triage publish` opened the digest as one issue, and GitHub
  refuses an issue body over 65,536 characters, so a long digest was never published. A digest that long now
  continues in comments on the digest issue, cut between topics. The state the next run reads (`since`) is written
  into the issue body last, once every part is posted: a digest that failed half way carries none, and the next run
  starts from the last complete digest instead of skipping what this one did not post. The link to the digest is
  posted once on each issue and pull request still open (a pull request's conversation comments no longer make it a
  second thread); a closed one, whose discussion is over, gets no comment. The state is read only from a line of its
  own, the last one, so a quoted comment cannot move it.
