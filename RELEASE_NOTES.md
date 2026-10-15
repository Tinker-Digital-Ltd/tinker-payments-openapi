# Merchant lifecycle contract (unreleased)

Added all eleven refund, merchant withdrawal and checkout cancellation operations, typed request/resource/capability/error/pagination schemas, and shared HTTP/signature fixtures for all seven SDKs. Reconciled versioned base URLs and existing initiation/query field names and success envelopes with runtime handlers.

The specification preserves request acceptance, review and unknown outcomes independently of financial completion. App withdrawal grants default off; banking evidence stays private. SDK packages must follow backend deployment and verified sandbox parity. No deployment or publication is implied by contract fixture checks.
