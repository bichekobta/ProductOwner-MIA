import { NextRequest } from 'next/server';
import { triggerDeveloperEvents } from '../stream/route';

export async function POST(request: NextRequest) {
  try {
    const formData = await request.formData();
    const message = formData.get('message') as string;
    const agent = formData.get('agent') as string;

    console.log('👨‍💻 Developer message received:', { message, agent });

    // Log attached files if any
    const files: File[] = [];
    for (const [key, value] of formData.entries()) {
      if (key.startsWith('file_') && value instanceof File) {
        files.push(value);
        console.log(`📎 File attached: ${value.name} (${value.size} bytes)`);
      }
    }

    // Trigger the developer event sequence
    const threadId = 'demo-thread-456'; // This should match the thread_id from the stream
    triggerDeveloperEvents(threadId, message);

    // Simulate processing delay
    await new Promise(resolve => setTimeout(resolve, 500));

    // Return success response
    return new Response(JSON.stringify({
      success: true,
      agent: 'developer',
      message: 'Message received and processing started',
      messageId: Date.now().toString(),
      timestamp: new Date().toISOString(),
      filesReceived: files.length
    }), {
      status: 200,
      headers: {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Methods': 'POST',
        'Access-Control-Allow-Headers': 'Content-Type',
      },
    });

  } catch (error) {
    console.error('❌ Error processing developer message:', error);

    return new Response(JSON.stringify({
      success: false,
      error: 'Failed to process message',
      timestamp: new Date().toISOString()
    }), {
      status: 500,
      headers: {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
      },
    });
  }
}

export async function OPTIONS() {
  return new Response(null, {
    status: 200,
    headers: {
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Methods': 'POST, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type',
    },
  });
}