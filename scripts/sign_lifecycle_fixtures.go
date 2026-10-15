package main

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"os"
)

func main() {
	root := "fixtures/"
	raw, err := os.ReadFile(root + "merchant-lifecycle.json")
	if err != nil {
		panic(err)
	}
	var fixture struct {
		Cases []struct {
			Operation string
			Response  struct {
				Data interface{} `json:"data"`
			} `json:"response"`
		} `json:"cases"`
	}
	if err = json.Unmarshal(raw, &fixture); err != nil {
		panic(err)
	}
	for _, item := range []struct{ operation, key, event, file string }{{"refund", "refund", "refund.updated.v1", "refund-webhook.json"}, {"request_payout", "withdrawal", "withdrawal.updated.v1", "withdrawal-webhook.json"}, {"cancel_checkout", "cancellation", "checkout.cancellation.updated.v1", "checkout-cancellation-webhook.json"}} {
		var resource interface{}
		for _, row := range fixture.Cases {
			if row.Operation == item.operation {
				resource = row.Response.Data.(map[string]interface{})[item.key]
			}
		}
		payload := struct {
			ID        string                 `json:"id"`
			Type      string                 `json:"type"`
			Source    string                 `json:"source"`
			Timestamp string                 `json:"timestamp"`
			Data      map[string]interface{} `json:"data"`
			Meta      map[string]interface{} `json:"meta"`
		}{"evt_" + item.operation + "_fixture", item.event, "payment", "2026-10-15T10:00:00Z", map[string]interface{}{"resource": resource}, map[string]interface{}{"app_id": "app-1", "version": "1.0"}}
		unsigned, err := json.Marshal(payload)
		if err != nil {
			panic(err)
		}
		mac := hmac.New(sha256.New, []byte("webhook-secret"))
		mac.Write(unsigned)
		var signed map[string]interface{}
		if err = json.Unmarshal(unsigned, &signed); err != nil {
			panic(err)
		}
		signed["security"] = map[string]string{"algorithm": "HMAC-SHA256", "signature": "sha256=" + hex.EncodeToString(mac.Sum(nil))}
		out, err := json.Marshal(signed)
		if err != nil {
			panic(err)
		}
		if err = os.WriteFile(root+item.file, append(out, '\n'), 0644); err != nil {
			panic(err)
		}
	}
}
