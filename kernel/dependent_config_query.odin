package kernel

@(export)
evaluate_dependent_config_query :: proc "c" (selector: u32, result: ^u64) -> u32 {
	switch selector {
	case 0: result^ = 4096
	case 1: result^ = u64(REQUIRED_SESSION_COUNT)
	case:
		result^ = 0
		return BOUNDED_USER_ARGUMENT_INVALID
	}
	return BOUNDED_USER_ARGUMENT_OK
}
