# Train a local Seneca tutor

Use **Settings → AI → Local tutor training** after you have a set of useful saved tutor replies. The review works with chats saved from OpenRouter, including the Nemotron route you chose, and other configured providers. It reads the saved question and answer. Use exchanges that make sense on their own, check the answer, remove personal details, and confirm your provider and model license allow training on the reply. Older chats can contain replies from several providers. Seneca cannot identify the provider for every saved turn.

Approve **8–128 exchanges**, then export a password-protected `.seneca-training` file. The review masks recognizable credentials and personal data. It skips turns with recorded source excerpts. Drafts, files, images, recordings, account details, and request context are excluded. Treat both your training file and trained adapter as private. Seneca does not add either to cloud sync.

## Train on your computer

Use Python 3.12 and a separately downloaded **Qwen2 or Qwen2.5 Instruct** checkpoint in Hugging Face Transformers format, such as [Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct). Choose a local folder containing the tokenizer, chat template, configuration, and safetensors weights. Check the base model license. The trainer loads the checkpoint from disk and runs on the CPU. Short examples and one epoch are a good starting point. Training time depends on the model, examples, and device.

From the source checkout's `desktop/` folder, create and activate a new Python environment. Install PyTorch for your platform using the [PyTorch installer](https://pytorch.org/get-started/locally/), then run:

```sh
python -m pip install -r requirements-local-tutor.txt
python -m tools.local_tutor train --base "path/to/base-model" --examples "path/to/examples.seneca-training" --output "path/to/new-adapter" --epochs 1
```

Enter your training file password when prompted. The trainer updates a LoRA adapter while leaving the base weights intact. It keeps a few questions out of training and reports their prediction loss before and after. Compare answers to a few new questions yourself before depending on the adapter. The report contains only counts and loss values. The adapter may learn details from your examples. To remove learned material, stop the tutor, remove that adapter, and train a fresh one with revised examples. Deleting a chat leaves any adapter you already trained in place.

## Use it in Seneca

Start the optional helper with the same base folder:

```sh
python -m tools.local_tutor serve --base "path/to/base-model" --adapter "path/to/new-adapter"
```

In **Settings → AI → AI tutor connection**, choose **Local**, enter `http://127.0.0.1:11435/v1` as the Base URL and `seneca-local-tutor` as the model. Leave the API key empty. Keep the helper running while you chat. **Privacy & backup → Local-only AI** blocks cloud AI if you want to use the local tutor exclusively. Provider settings change only when you choose a connection. The trainer and helper run separately from Seneca and neither downloads a model nor sends your examples to a cloud provider.
