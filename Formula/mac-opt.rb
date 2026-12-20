class MacOpt < Formula
  desc "Developer-first macOS storage optimizer and disk cleaner TUI"
  homepage "https://github.com/ShMazumder/optimize-macos"
  url "https://github.com/ShMazumder/optimize-macos/archive/refs/tags/v0.2.0.tar.gz"
  sha256 "REPLACE_AFTER_V0_2_0_RELEASE"
  license "MIT"

  depends_on :macos
  depends_on "python@3.12"

  def install
    virtualenv_create(libexec, "python3.12")
    system libexec/"bin/pip", "install", "--no-cache-dir", buildpath
    bin.install_symlink libexec/"bin/mac-opt"
  end

  test do
    assert_match "mac-opt #{version}", shell_output("#{bin}/mac-opt --version")
  end
end
