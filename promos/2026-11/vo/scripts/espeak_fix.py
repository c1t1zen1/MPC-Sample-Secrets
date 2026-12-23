# The espeakng-loader wheel's dylib ignores its data path on macOS; use Homebrew's espeak-ng instead.
import espeakng_loader
espeakng_loader.get_library_path = lambda: "/opt/homebrew/lib/libespeak-ng.dylib"
espeakng_loader.get_data_path = lambda: "/opt/homebrew/Cellar/espeak-ng/1.52.0/share/espeak-ng-data"
