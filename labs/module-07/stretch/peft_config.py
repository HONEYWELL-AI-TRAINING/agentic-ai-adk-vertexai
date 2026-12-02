"""LoRA and QLoRA for an open model with Hugging Face PEFT (guide §7.1). READ, DO NOT RUN in the lab.

It needs ``torch``, ``transformers``, ``peft``, ``bitsandbytes`` and a GPU, none of which the course installs. It is here
so that you can set it beside ``ticket_classifier/lora.py``: ``r`` is the same rank, ``target_modules`` says which weight
matrices get an adapter, and the 4-bit ``BitsAndBytesConfig`` is what makes it QLoRA.
"""

import os

import torch
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from transformers import AutoModelForCausalLM, BitsAndBytesConfig

MODEL = os.environ["OPEN_MODEL"]                          # an open checkpoint you are licensed to use

quantisation = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                  bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.bfloat16)
model = AutoModelForCausalLM.from_pretrained(MODEL, quantization_config=quantisation)    # QLoRA: frozen 4-bit weights
model = prepare_model_for_kbit_training(model)

adapter = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, bias="none",
                     target_modules=["q_proj", "v_proj"], task_type="CAUSAL_LM")        # the trainable part
model = get_peft_model(model, adapter)
model.print_trainable_parameters()
