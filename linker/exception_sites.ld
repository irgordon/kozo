/* Evaluate after fixture assignments, not beside the production defaults. */
ASSERT((__kozo_authorized_pf_rip == 0) || (__kozo_authorized_ud2_rip == 0),
       "PF and UD recovery sites cannot both be armed")
