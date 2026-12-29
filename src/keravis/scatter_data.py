import json


def collect_scores(game_data):
    """Summarise the recorded games for the scatter plot."""
    rounds = []
    for file in sorted(game_data.glob("*.json")):
        document = json.loads(file.read_text())
        rounds.append(
            {
                "score": len(document["history"]),
                "timestamp": document["timestamp"],
                "round": document["round"],
            }
        )

    minimum = min((entry["timestamp"] for entry in rounds), default=0)
    for entry in rounds:
        entry["timestamp"] -= minimum
    return {"data": rounds}
