"""Certificate Generator Pro - entry point."""
from gui import CertificateApp


def main() -> None:
    app = CertificateApp()
    app.mainloop()


if __name__ == "__main__":
    main()
