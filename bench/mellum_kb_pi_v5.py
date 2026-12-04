"""Same KB execution/grading, with the complete literal-plan capability available.

The new prepared tool is registered by the real extension. As with earlier
prepared tools, the explicit evaluation registry must permit its activation.
"""
import mellum_kb_pi_v4 as base

base.host.ALL_TOOLS = list(dict.fromkeys([*base.host.ALL_TOOLS, 'literal_compound_target']))

if __name__ == '__main__':
    base.main()
