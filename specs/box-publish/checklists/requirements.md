# Publication requirements

- [x] Both receivers share the push door, pinned hook, status and read-back checks.
- [x] Only one qualified repository and one non-default branch can receive the checked tip.
- [x] Competing writes survive both race windows and a dropped reply.
- [x] The host helper supplies credentials after import checks.
- [x] Unconfirmed pushes require inspection. Preventing automatic retries depends on the receiver honoring `Connection: close`.
- [x] The README reserves the live trial and writer restrictions for host qualification.
