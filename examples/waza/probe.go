// Run inside a disposable Waza v0.42.2 checkout. See README.md.
package main

import (
	"encoding/json"
	"os"

	"github.com/microsoft/waza/internal/models"
	"github.com/microsoft/waza/internal/orchestration"
)

type object = map[string]any

func must[T any](v T, err error) T {
	if err != nil {
		panic(err)
	}
	return v
}

func decode(data []byte) object {
	var v object
	if err := json.Unmarshal(data, &v); err != nil {
		panic(err)
	}
	return v
}

func firstAnswer(report object) object {
	task := report["tasks"].([]any)[0].(object)
	run := task["runs"].([]any)[0].(object)
	return run["validations"].(object)["answer"].(object)
}

func roundTrip(report object) object {
	out := must(models.ParseEvaluationOutcome(must(json.Marshal(report)), "probe"))
	return firstAnswer(decode(must(json.Marshal(out))))
}

func historical(version string) object {
	path := "internal/testdata/compatibility/v1/results-" + version + ".json"
	report := decode(must(os.ReadFile(path)))
	answer := firstAnswer(report)
	results := object{"original": roundTrip(report)["score"]}
	// Change one field in memory. Do not recompute or use stored summaries.
	answer["score"] = 0
	results["zero"] = roundTrip(report)["score"]
	answer["score"] = nil
	results["null"] = roundTrip(report)["score"]
	delete(answer, "score")
	results["omitted"] = roundTrip(report)["score"]
	return results
}

func pair(second string) object {
	runs := []object{
		decode([]byte(`{"run_number":1,"status":"passed","validations":{"answer":{"score":1,"passed":true}}}`)),
		decode([]byte(second)),
	}
	runs[1]["run_number"] = 2
	report := object{"schemaVersion": "1.9", "tasks": []object{{"runs": runs}}}
	out := must(models.ParseEvaluationOutcome(must(json.Marshal(report)), "probe"))
	parsed := out.TestOutcomes[0].Runs
	stats := orchestration.ComputeTestStats(parsed)
	return object{
		"input": runs, "saved_validations": parsed[1].Validations,
		"avg_score": stats.AvgScore, "pass_rate": stats.PassRate,
		"flaky": stats.Flaky, "error_runs": stats.ErrorRuns,
	}
}

func main() {
	results := object{
		"compatibility": object{"1.0": historical("1.0"), "1.4": historical("1.4")},
		"pairs": object{
			"zero":         pair(`{"status":"failed","validations":{"answer":{"score":0,"passed":false}}}`),
			"omitted":      pair(`{"status":"failed","validations":{"answer":{"passed":false}}}`),
			"null":         pair(`{"status":"failed","validations":{"answer":{"score":null,"passed":false}}}`),
			"empty":        pair(`{"status":"error","validations":{},"error_msg":"interrupted"}`),
			"partial":      pair(`{"status":"error","validations":{},"partial_validations":{"style":{"score":1,"passed":true}},"error_msg":"interrupted"}`),
			"scored_error": pair(`{"status":"error","validations":{"answer":{"score":1,"passed":true}},"error_msg":"interrupted"}`),
			"skipped":      pair(`{"status":"skipped","validations":{}}`),
		},
	}
	enc := json.NewEncoder(os.Stdout)
	enc.SetIndent("", "  ")
	if err := enc.Encode(results); err != nil {
		panic(err)
	}
}
