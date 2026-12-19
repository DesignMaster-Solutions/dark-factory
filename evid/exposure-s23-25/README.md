# Exposure runs 23 to 25 (19 Dec 2026, 11:05 to 11:29 SP)

No room work: BAND (app.band.ai) was unstable. Run 23: room creation hung past 60 s. Run 24: creation answered
502 Bad gateway. Run 25: creation passed on its third try (retry added in a950cf3), then the kickoff post hung
past 60 s. Since then a run is dispatched only after five probes in a row, 3 min apart, in which both the
seat model and an authenticated BAND read answer (evid/model-up.sh, evid/band-up.sh).
