"""Compatibility entry delegating to the explicit original-Owner application."""


def main(argv=None):
    from material_pipeline_integration_r1.application_factory import main as application_main
    return application_main(argv, profile="multiwall")


if __name__ == "__main__":
    raise SystemExit(main())
