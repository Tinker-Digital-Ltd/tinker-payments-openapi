package main

import (
	"errors"
	"fmt"
	"os"
	"strings"

	tinker "github.com/Tinker-Digital-Ltd/tinker-payments-go-sdk/tinker"
	apierrors "github.com/Tinker-Digital-Ltd/tinker-payments-go-sdk/tinker/errors"
	"github.com/Tinker-Digital-Ltd/tinker-payments-go-sdk/tinker/model/dto"
	"github.com/Tinker-Digital-Ltd/tinker-payments-go-sdk/tinker/types"
)

func check(err error) {
	if err != nil {
		panic(err)
	}
}

func main() {
	client := tinker.NewPayments(os.Getenv("TINKER_PUBLIC_KEY"), os.Getenv("TINKER_SECRET_KEY"), nil, os.Getenv("TINKER_BASE_URL"))
	tx := client.Transactions()

	providers, err := tx.Capabilities("KES", "KE")
	check(err)
	for _, p := range providers.Providers {
		if p.Gateway == "futurepay" {
			fmt.Println("capabilities", p.Gateway, "refund="+p.Capabilities["refund"])
		}
	}

	started, err := tx.Initiate(&dto.InitiatePaymentRequestDto{Amount: 100, Currency: "KES", Gateway: "futurepay", MerchantReference: "ORDER-2", ReturnURL: "https://example.com/return"})
	check(err)
	fmt.Println("initiated", started.InitiationData.PaymentReference, started.Status)

	for _, reference := range []string{"PAY-future1", "PAY-done", "PAY-new"} {
		found, err := tx.Query(&dto.QueryPaymentRequestDto{PaymentReference: reference, Gateway: "futurepay"})
		check(err)
		switch found.Status {
		case types.SUCCESS, types.REVERSED, types.FAILED, types.CANCELLED:
			fmt.Println(reference, found.Status)
		default:
			fmt.Println(reference, found.Status, "keep waiting")
		}
	}

	phone, method := "+254712345678", "apple_pay"
	_, err = tx.Initiate(&dto.InitiatePaymentRequestDto{Amount: 100, Currency: "KES", Gateway: types.MPESA, MerchantReference: "ORDER-1", ReturnURL: "https://example.com/return", CustomerPhone: &phone, PaymentMethod: &method})
	var refused *apierrors.FeatureNotSupportedException
	if errors.As(err, &refused) {
		fmt.Println("unsupported", refused.Gateway, refused.Feature, strings.Join(refused.Alternatives, ","))
	}
}
