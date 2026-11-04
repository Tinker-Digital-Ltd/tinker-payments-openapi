package main

import (
	"encoding/json"
	"errors"
	"fmt"
	tinker "github.com/Tinker-Digital-Ltd/tinker-payments-go-sdk/tinker"
	apierrors "github.com/Tinker-Digital-Ltd/tinker-payments-go-sdk/tinker/errors"
	"github.com/Tinker-Digital-Ltd/tinker-payments-go-sdk/tinker/model"
	"github.com/Tinker-Digital-Ltd/tinker-payments-go-sdk/tinker/model/dto"
	"github.com/Tinker-Digital-Ltd/tinker-payments-go-sdk/tinker/types"
	"net/url"
	"os"
)

func must[T any](value T, err error) T {
	if err != nil {
		panic(err)
	}
	return value
}
func check(ok bool) {
	if !ok {
		panic("SDK local acceptance assertion failed")
	}
}
func main() {
	raw := must(os.ReadFile(os.Getenv("TINKER_LOCAL_FIXTURE")))
	var f map[string]string
	if err := json.Unmarshal(raw, &f); err != nil {
		panic(err)
	}
	target := must(url.Parse(f["url"]))
	check(target.Scheme == "http" && (target.Hostname() == "127.0.0.1" || target.Hostname() == "localhost"))
	client := tinker.NewPayments("public", "secret", nil, f["url"])
	tx, payouts := client.Transactions(), client.Payouts()
	if os.Getenv("TINKER_LOCAL_STAGE") == "verify" {
		check(must(payouts.Get(f["payout_id"])).Status == model.PayoutStatusPaid)
		check(must(payouts.Get(f["rejected_payout_id"])).Status == model.PayoutStatusRejected)
		fmt.Println("{}")
		return
	}
	amount := 100.0
	refundBody := model.RefundRequest{Amount: &amount, Reason: model.RefundReasonRequestedByCustomer}
	refund := must(tx.Refund(f["paid_payment_id"], refundBody, "refund"))
	check(refund.Refund.Status == model.RefundStatusPendingReview)
	check(must(tx.Refund(f["paid_payment_id"], refundBody, "refund")).Replayed)
	check(must(tx.Refunds(f["paid_payment_id"])).Refunds[0].ID == refund.Refund.ID)
	check(must(tx.GetRefund(f["paid_payment_id"], refund.Refund.ID)).ID == refund.Refund.ID)
	found := false
	for _, method := range must(payouts.Methods()) {
		if method.ID == f["payout_method_id"] {
			found = method.IsVerified && method.MaskedDestination == "****7890"
		}
	}
	check(found)
	currency := "JPY"
	quote := must(payouts.Quote(model.PayoutQuoteRequest{PayoutMethodID: f["payout_method_id"], Amount: 100, Currency: &currency}))
	check(quote.FeeAmount == 2 && quote.NetAmount != nil && *quote.NetAmount == 98)
	body := model.PayoutRequest{PayoutMethodID: f["payout_method_id"], Amount: 100, Currency: currency, ExpectedFeeAmount: quote.FeeAmount}
	payout := must(payouts.Request(body, "payout"))
	replay := must(payouts.Request(body, "payout"))
	check(replay.Replayed && replay.Withdrawal.ID == payout.Withdrawal.ID)
	reject := must(payouts.Request(body, "reject"))
	perPage := 10
	status := model.PayoutStatusPendingApproval
	check(must(payouts.List(model.PayoutFilters{Status: &status, Currency: &currency, PerPage: &perPage})).Pagination.Total == 2)
	check(must(payouts.Get(payout.Withdrawal.ID)).Status == model.PayoutStatusPendingApproval)
	cancellationBody := model.CancellationRequest{Reason: "Customer left checkout"}
	cancellation := must(tx.CancelCheckout(f["unpaid_payment_id"], cancellationBody, "cancel"))
	check(cancellation.Cancellation.Status == model.CancellationStatusCancelled)
	check(must(tx.Cancellations(f["unpaid_payment_id"])).Cancellations[0].ID == cancellation.Cancellation.ID)
	check(must(tx.GetCancellation(f["unpaid_payment_id"], cancellation.Cancellation.ID)).Status == model.CancellationStatusCancelled)
	_, err := tx.CancelCheckout(f["unsupported_payment_id"], cancellationBody, "unsupported")
	var failure *apierrors.ApiException
	check(errors.As(err, &failure) && failure.HTTPStatus == 422 && failure.ErrorCode == "FEATURE_NOT_SUPPORTED")
	details := failure.Details["error"].(map[string]interface{})["details"].(map[string]interface{})
	check(details["gateway"] == "paystack" && details["feature"] == "checkout_cancellation")
	check(must(tx.CancelCheckout(f["unknown_payment_id"], cancellationBody, "unknown")).Cancellation.Status == model.CancellationStatusOutcomeUnknown)
	found = false
	for _, provider := range must(tx.Capabilities("", "")) {
		if provider.Gateway == "futurepay" && provider.Capabilities["pay_checkout"] == "native" && provider.Capabilities["checkout_cancellation"] == "unavailable" {
			found = true
		}
	}
	check(found)
	initiated := must(tx.Initiate(&dto.InitiatePaymentRequestDto{Amount: 100, Currency: "KES", Gateway: "futurepay", MerchantReference: "local-futurepay", ReturnURL: "https://example.com/return"}))
	check(initiated.InitiationData.PaymentReference == "fp-1")
	check(must(tx.Query(&dto.QueryPaymentRequestDto{PaymentReference: "fp-1", Gateway: "futurepay"})).Status == types.SUCCESS)
	output := must(json.Marshal(map[string]string{"refund_id": refund.Refund.ID, "payout_id": payout.Withdrawal.ID, "rejected_payout_id": reject.Withdrawal.ID}))
	fmt.Println(string(output))
}
