package profiles

import "testing"

func TestEmbeddedKeys(t *testing.T) {
	entries, err := keys.ReadDir(".")
	if err != nil {
		t.Fatal(err)
	}
	for _, e := range entries {
		switch e.Name() {
		case "trial.pub":
		case "release.pub":
			if len(ReleaseKey()) != 32 {
				t.Fatal("expected raw 32-byte Ed25519 public key")
			}
		default:
			t.Error("unexpected file embedded in key directory")
		}
	}
}
