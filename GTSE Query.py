from google.cloud import translate_v2 as translate

translate_client = translate.Client()

# Example text from your CSV file
text_to_translate = "Me encanta este producto."

# Translates the text into English
result = translate_client.translate(text_to_translate, target_language='en')

print(result['translatedText']) # Prints: "I love this product."
