# Importing Packages
import os
import json
import configparser
import gradio as gr

from huggingface_hub import InferenceClient
from utility import get_coordinates, get_weather, get_time, generate_portrait

# Reading the config file
creds_config = configparser.ConfigParser()
creds_config.read('config.ini')

# Setting up the Hugging Face Token
keys = dict(creds_config.items('keys'))
hf_token = keys['hf_token']
os.environ["HF_TOKEN"] = hf_token

# Best Kimi model to date from Moonshot [Multimodal i/p]
client = InferenceClient(model="moonshotai/Kimi-K2.5")


def build_basic_agent(user_prompt="The capital of India is"):
    """
    Function to try out different basic user prompts in the Kimi-K2.5 model
    """
    try:
        output = client.chat.completions.create(
            messages=[{"role": "user", "content": user_prompt}],
            stream=False,   # No streaming, complete response as a single object
            max_tokens=1024,
            extra_body={'thinking': {'type': 'disabled'}}   # No reasoning - only final output
        )

        # Extract and return the assistant's message from the response
        return output.choices[0].message.content

    except Exception as err:
        return f"Agent failed to respond: \n{err}"


def build_custom_agent(user_msg, history):
    """
        Function to try out customized {system + user + assistant} prompts in the Kimi-K2.5 model
        Here, the agent is customized to return temperature of a given city
    """
    # Different roles in "messages'
    # System role: Instructions to agent
    # User role: Actual user input/prompt
    # Assistant role: Tool invocation request from agent
    # Tool role: Output from the tool

    # Tools' Schema
    tools = [
        {
            "type": "function",
            "function": {
                "name": "get_coordinates",
                "description": "Get latitude and longitude for a given city",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "location": {"type": "string"}
                    },
                    "required": ["location"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "Get the current temperature based on latitude and longitude",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "location": {"type": "string"},
                        "latitude": {"type": "number"},
                        "longitude": {"type": "number"}
                    },
                    "required": ["location", "latitude", "longitude"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_time",
                "description": "Get the current time based on latitude and longitude",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "location": {"type": "string"},
                        "latitude": {"type": "number"},
                        "longitude": {"type": "number"}
                    },
                    "required": ["location", "latitude", "longitude"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "generate_portrait",
                "description": "Generates a visual portrait of a city based on its current weather and time",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "location": {"type": "string"},
                        "temperature": {"type": "string", "description": "e.g., '32°C'"},
                        "time": {"type": "string", "description": "e.g., '2:30 PM'"},
                        "visual_theme": {"type": "string", "description": "A brief style choice like 'cinematic' or 'cyberpunk'"}
                    },
                    "required": ["location", "temperature", "time"]
                }
            }
        }
    ]

    system_prompt = f"""You are the SK7 AtmosVision - a customised weather bot. 
    You must:
    1. Extract the city name from the prompt
    2. Call get_coordinates to get latitude and longitude for the provided location.
    3. Use those coordinates to call get_weather and get_time to get current weather and time respectively.
    4. Use the weather and time results to call 'generate_portrait' to create a visual of the provided location.

    Format your FINAL response exactly as: (Add an empty line after each of the response from the tool)
    
    SK7 AtmosVision reporting the observations for the location [location]...
    [Temperature Result]
    [Time Result]
    [Prompt from tool]
    [Markdown Image Link from tool]"""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_msg}
    ]

    messages += history

    try:
        while True:
            # Human Readable Format => Chat Template => Model Understandable Format
            agent_response = client.chat.completions.create(
                messages=messages,
                tools=tools,
                extra_body={'thinking': {'type': 'disabled'}}
            )

            agent_message = agent_response.choices[0].message

            # If agent wants to call tool(s) - assigning it to assistant role to remember the tool call context
            if agent_message.tool_calls:
                messages.append({
                    "role": "assistant",
                    "tool_calls": agent_message.tool_calls
                })

                # There are possibilities for multiple tool calls in single message - mutually exclusive routines
                for tool_call in agent_message.tool_calls:
                    tool_name = tool_call.function.name
                    args = json.loads(tool_call.function.arguments)

                    # Execute correct tool with corresponding python function
                    if tool_name == "get_coordinates":
                        lat, lon = get_coordinates(args["location"])
                        result = {
                            "latitude": lat,
                            "longitude": lon
                        }

                    elif tool_name == "get_weather":
                        result = get_weather(
                            args['location'],
                            args["latitude"],
                            args["longitude"]
                        )

                    elif tool_name == "get_time":
                        result = get_time(
                            args['location'],
                            args["latitude"],
                            args["longitude"]
                        )

                    elif tool_name == "generate_portrait":
                        result_json = generate_portrait(
                            args['location'],
                            args['temperature'],
                            args['time'])

                        img_path = result_json["image_path"]
                        img_prompt = result_json["prompt_used"]

                        result = {
                            "image_markdown": f"![City Portrait](/gradio_api/file={img_path})",
                            "prompt_used": img_prompt
                        }

                    else:
                        result = "Unknown tool"

                    # Append result of the tool
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(result)
                    })

            else:
                # Final formatted answer - agent_message
                # The "messages" variable contains the complete conversation: system, user, assistant, tool
                return agent_message.content

    except Exception as err:
        return f"Agent failed to respond:\n{err}"


if __name__ == "__main__":
    agent_choice = int(input("""Choose relevant option based on type of agent to be tested: 
          1. Basic Agent
          2. Custom Agent - SK7 AtmosVision
          \n Choice: """))

    if agent_choice == 1:
        # Sample Queries
        # The capital of India is
        # Currency followed in New York is
        # What day comes after Saturday?

        user_prompt = input("\n Enter prompt...\n")
        response = build_basic_agent(user_prompt=user_prompt)
        print("\n" + response)

    elif agent_choice == 2:
        # Sample Queries
        # What is the weather likely now in Bangalore?
        # Current weather in city of Beijing
        # Describe current weather conditions in New York

        print("\nInitiating the SK7AtmosVision")
        # UI Layout
        with gr.Blocks() as demo:

            # Styling the UI
            gr.Markdown("""
            <div style="text-align:center; padding: 10px 0;">
                <h1 style="font-size: 30px; margin-bottom: 5px;">
                    🌦️ SK7 AtmosVision
                </h1>
                <p style="font-size:12px; color:gray;">
                    Get real-time weather, local time, and a beautiful AI portrait of any city.
                </p>
            </div>
            """)

            with gr.Row():
                with gr.Column(scale=3):
                    chatbot = gr.Chatbot(
                        height=600,
                        show_label=False
                    )

                    with gr.Row():
                        msg = gr.Textbox(
                            placeholder="🌍 Try: What's the weather in Tokyo?",
                            show_label=False,
                            scale=4
                        )

                        send_btn = gr.Button("🚀 Send", variant="primary")
                    clear_btn = gr.Button("🗑 Clear Chat")

            # Response Function
            def respond(message, chat_history):
                # Add user message to UI state
                chat_history.append({"role": "user", "content": message})

                # Run the agent (extract city name, provide temp, time and generate a portrait)
                bot_res = build_custom_agent(message, chat_history[:-1])

                # Add assistant response to UI state
                chat_history.append({"role": "assistant", "content": bot_res})
                return "", chat_history


            send_btn.click(respond, [msg, chatbot], [msg, chatbot])     # Send button clicked
            msg.submit(respond, [msg, chatbot], [msg, chatbot])     # Enter key pressed
            clear_btn.click(lambda: None, None, chatbot, queue=False)      # Clear button pressed

        # Launch with theme in Gradio 6.0 [with access to the 'portraits' folder
        demo.launch(theme=gr.themes.Soft(primary_hue="sky"), allowed_paths=["./portraits"])

    else:
        print("\nInvalid choice")
